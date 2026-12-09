"""🦋 Flutter successors: the successor studios' tools, the migration inventory's heuristic and the capture matrix."""

import datetime as dt
import importlib.util
import json
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path

import pytest

import pysaiyanweboo as u
from support import cli_args, node26, node_value

ROOT = Path(__file__).resolve().parents[1]


# ═══ 🦋 successor tools ═══════════════════════════════════════════════════════════════════════════════════
# Golden behavior and cross-runtime checks for the Flutter successor tools.

def js_call(module, expression, payload):
    """``expression`` over ``m`` (the module) and ``data`` (the payload) in Node, after composition.js (which the studio modules expect loaded)."""
    node26() or pytest.skip('Node 26+ required')
    return node_value(f"await import('./js/composition.js');const m=await import('./js/{module}');", expression, payload)


def test_garden_golden_rewards_noop_and_replay():
    assert u.play_random(42) == 11355432
    r = u.counter_garden(42, [1] * 20)
    assert r['mask'] == '21040318072b0018'
    assert r['rewards'] == ['⭐', '🎵']
    assert r['value'] == 20 and len(r['cells']) == 16
    assert u.counter_garden(42, [10] * 10) == {**u.counter_garden(42, [10] * 11), 'actions': [10] * 10}
    assert u.counter_garden(42, [1, -1])['value'] == 0
    assert u.counter_garden(42, [])['mask'] == '0000000000000000'
    for seed, actions in [(True, []), (2**32, []), (1, [True]), (1, [2]), (1, [1]*4097), (1, None)]:
        with pytest.raises(ValueError):
            u.counter_garden(seed, actions)


def test_garden_and_quest_cross_runtime():
    rng = random.Random(20261103)
    cases = [[rng.randrange(2**32), [rng.choice([-10,-5,-1,1,5,10]) for _ in range(rng.randrange(150))]] for _ in range(250)]
    assert js_call('play.js', 'data.map(c=>m.counterGarden(...c))', cases) == [u.counter_garden(*c) for c in cases]
    rounds = [[seed, i] for seed in (0, 1, 42, 2**32-1) for i in range(36)]
    assert js_call('play.js', 'data.map(c=>m.ironyRound(...c))', rounds) == [u.irony_round(*c) for c in rounds]
    for seed in (0, 1, 42):
        cards = [u.irony_round(seed, i)['card'] for i in range(60)]
        assert all(a != b for a,b in zip(cards,cards[1:]))
        assert all(len(set(cards[i:i+6])) == 6 for i in range(0,60,6))


def test_quest_replay_rejects_modified_shape():
    cases = [None, {}, {'schema': u.PLAY_SCHEMA, 'seed': 42, 'actions': [], 'answers': [3]},
             {'schema': u.PLAY_SCHEMA, 'seed': 42, 'actions': [True], 'answers': []},
             {'schema': u.PLAY_SCHEMA, 'seed': 42, 'actions': [], 'answers': [], 'reward': 999}]
    assert js_call('play.js', 'data.map(c=>{try{m.validateReplay(c);return false}catch{return true}})', cases) == [True]*len(cases)


PLAYBACK_PLAN = [
    {"note": "A4", "start_us": 0, "duration_us": 250000},
    {"note": "C5", "start_us": 250000, "duration_us": 250000},
]


def test_python_tonejs_values_use_existing_player():
    from pswlib import tonejs

    first = tonejs.note("C4", 250000)
    second = tonejs.note(440, 212500, start_us=500000)
    plan = tonejs.score(second, first)
    assert plan == [first, second]
    assert plan[0] is not first
    markup = tonejs.player_html(plan, id="score-one", module_base="./pswb",
                                tone_module="./tone-studio.min.js", oscillator="triangle",
                                volume_db=-24, title="<score>")
    # BlueProbe observes the actual decoded attribute in the staged-provider lane.
    assert 'id="score-one" data-tone-plan=' in markup
    assert "&lt;score&gt;" in markup
    assert 'import {bindPlannedAudio} from "./pswb/js/studio-audio.js";' in markup
    assert '() => import("./tone-studio.min.js")' in markup
    assert "new Tone" not in markup and "triggerAttackRelease" not in markup
    assert "autoplay" not in markup

    for pitch in (None, True, "", "C 4", 0, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            tonejs.note(pitch, 1)
    for start, duration in ((-1, 1), (0, 0), (0, True), (u.MEDIA_MAX_US, 1)):
        with pytest.raises(ValueError):
            tonejs.note("C4", duration, start_us=start)
    with pytest.raises(ValueError):
        tonejs.score(first, first)
    with pytest.raises(ValueError):
        tonejs.score()
    for option in ({"gate_ratio": 0}, {"oscillator": "unknown"}, {"volume_db": 1},
                   {"tone_module": "https://example.com/tone.js"}, {"module_base": "//remote"}):
        args = {"id": "score", "module_base": "./pswb", "tone_module": "./tone.js"}
        with pytest.raises(ValueError):
            tonejs.player_html(plan, **(args | option))

    result = js_call("studio-audio.js", """await(async()=>{
        const calls=[], synths=[], buttons={play:{},stop:{},status:{}};
        let loads=0,disposed=0,hide;
        globalThis.window={addEventListener:(name,fn)=>{if(name==="pagehide")hide=fn}};
        globalThis.requestAnimationFrame=()=>1;
        globalThis.cancelAnimationFrame=()=>{};
        const engine={start:async()=>{},now:()=>10,getContext:()=>({rawContext:{currentTime:10}}),
          Synth:class{constructor(options){synths.push(options)}toDestination(){return this}
          triggerAttackRelease(...args){calls.push(args)}dispose(){disposed++}}};
        const box={dataset:{tonePlan:JSON.stringify(data)},
          querySelector:s=>buttons[s.slice(11,-1)]};
        m.bindPlannedAudio(box,async()=>{loads++;return engine},
          {gateRatio:1,oscillator:"triangle",volumeDb:-24});
        const before=loads;
        await buttons.play.onclick();
        const playing=buttons.status.textContent;
        buttons.stop.onclick();
        const stopped=buttons.status.textContent;
        await buttons.play.onclick();hide();
        return {before,loads,disposed,calls,synths,playing,stopped,hidden:buttons.status.textContent};
    })()""", plan)
    assert result == {
        "before": 0, "loads": 2, "disposed": 2,
        "calls": [["C4", .25, 10.05], [440, .2125, 10.55]] * 2,
        "synths": [{"volume": -24, "oscillator": {"type": "triangle"}}] * 2,
        "playing": "Scheduled 2 notes", "stopped": "Stopped", "hidden": "Stopped",
    }


def test_score_planning_is_not_owned_by_pswb():
    assert not any(hasattr(u, name) for name in ("studio_audio_plan", "song_arrangement", "song_audio_plan"))
    assert js_call('studio-audio.js', '[typeof m.audioPlan, typeof m.arrangeSong, typeof m.planSong]', None) == ["undefined"] * 3


def test_progression_golden_and_bounds():
    assert u.progression_notes('C','I V vi IV') == ['C4','E4','G4','G4','B4','D5','A4','C5','E5','F4','A4','C5']
    with pytest.raises(ValueError):
        u.progression_notes('C','not-a-chord')


def test_progression_and_player_stop_race():
    cases=[[key,prog,minor,4] for key in u.SEED_KEYS for minor in (False,True) for prog in ('I V vi IV','ii7 V7 Imaj7','i iv v i')]
    assert js_call('studio-audio.js','data.map(c=>m.progressionNotes(...c))',cases) == [u.progression_notes(k,p,minor=mi,octave=o) for k,p,mi,o in cases]
    expression='''await (async()=>{let resolve,voices=0,disposed=0,calls=[];const tone={start:async()=>{},now:()=>10,Synth:class{constructor(){voices++}toDestination(){return this}triggerAttackRelease(...a){calls.push(a)}dispose(){disposed++}}};const p=m.createAudioPlayer(()=>new Promise(r=>resolve=r));const pending=p.play(data);p.stop();resolve(tone);await pending;const q=m.createAudioPlayer(async()=>tone);await q.play(data);q.stop();return{voices,disposed,calls}})()'''
    result=js_call('studio-audio.js',expression,PLAYBACK_PLAN)
    assert result['voices']==result['disposed']==1
    assert result['calls'][0] == ['A4',0.2125,10.05]


def test_audio_wait_is_cancellable_and_bounded_without_a_device():
    expression="""await(async()=>{const tone={start:()=>new Promise(()=>{})},p=m.createAudioPlayer(async()=>tone,()=>{},5);let timeout=false;try{await p.play([])}catch(e){timeout=e.message==="audio start timeout"}const q=m.createAudioPlayer(()=>new Promise(()=>{}));const pending=q.play([]);q.stop();return{timeout,cancelled:await pending}})()"""
    assert js_call('studio-audio.js',expression,None)=={'timeout':True,'cancelled':None}


def test_audio_player_says_where_it_is_and_when_it_ends():
    """🎵 watch={position, end}: the seconds since the first note each frame, null when it stops, end() once after the last note."""
    expression="""await(async()=>{let at=10.05;const frames=[];globalThis.requestAnimationFrame=f=>{frames.push(f);return frames.length};globalThis.cancelAnimationFrame=()=>{};
const tone={start:async()=>{},now:()=>10,getContext:()=>({rawContext:{get currentTime(){return at}}}),Synth:class{toDestination(){return this}triggerAttackRelease(){}dispose(){}}};
const seen=[];let ended=0;const p=m.createAudioPlayer(async()=>tone,()=>{},4000,{position:s=>seen.push(s===null?null:Math.round(s*100)/100),end:()=>ended++});
const count=await p.play(data);for(const t of [10.05,10.3,10.6,10.9]){at=t;frames.shift()?.()}const run=frames.length;
const q=m.createAudioPlayer(async()=>tone,()=>{},4000,{position:s=>seen.push(s===null?'stopped':s)});await q.play(data);q.stop();frames.shift()?.();
return{count,seen,ended,run}})()"""
    result = js_call('studio-audio.js', expression, PLAYBACK_PLAN)   # two eighth notes at 120 bpm: 0.5 s in all
    assert result == {'count': 2, 'seen': [0, 0.25, None, 'stopped'], 'ended': 1, 'run': 0}


@pytest.mark.parametrize('options,durations', [
    (None, [0.425, 0.2125, 0.85]),
    ({'gateRatio': 1}, [0.5, 0.25, 1]),
    ({'gateRatio': 0.5}, [0.25, 0.125, 0.5]),
])
def test_audio_player_gate_changes_sound_length_without_consuming_rests(options, durations):
    """Leading/interior rests are gaps in the score, independent of note articulation."""
    plan = [
        {'note': 'C4', 'start_us': 250000, 'duration_us': 500000},
        {'note': 'D4', 'start_us': 1250000, 'duration_us': 250000},
        {'note': 'E4', 'start_us': 2000000, 'duration_us': 1000000},
    ]
    expression = """await(async()=>{
        const calls=[];let disposed=0;
        const tone={start:async()=>{},now:()=>10,Synth:class{
            toDestination(){return this}
            triggerAttackRelease(...args){calls.push(args)}
            dispose(){disposed++}
        }};
        const player=m.createAudioPlayer(async()=>tone,undefined,4000,{},data.options??undefined);
        const count=await player.play(data.plan);player.stop();
        return {calls,count,disposed,plan:data.plan};
    })()"""
    result = js_call('studio-audio.js', expression, {'options': options, 'plan': plan})
    assert result == {
        'calls': [[note, duration, at] for note, duration, at in zip(
            ['C4', 'D4', 'E4'], durations, [10.3, 11.3, 12.05])],
        'count': 3, 'disposed': 1, 'plan': plan,
    }


def test_audio_player_builds_the_voice_a_caller_names():
    """🎛 play(plan, voice): the loaded module's own ``voices`` registry (MAKIMONO's Tone build) says which instrument and options;
    no voice keeps the oscillator Synth; a name the registry does not own is refused, and nothing plays."""
    expression = """await(async()=>{
        const made=[];
        const instrument=name=>class{constructor(options){made.push([name,options])}toDestination(){return this}triggerAttackRelease(){}dispose(){}};
        const tone={start:async()=>{},now:()=>10,Synth:instrument('Synth'),MonoSynth:instrument('MonoSynth'),
          voices:{guitar:{icon:'🎸',instrument:'MonoSynth',options:{envelope:{decay:1.2}}},lost:{instrument:'Gone',options:{}}}};
        const player=m.createAudioPlayer(async()=>tone,undefined,4000,{},{volumeDb:-12});
        const counts=[await player.play(data,'guitar'),await player.play(data)];
        const refused=[];
        for(const name of ['lost','missing','__proto__','constructor','toString'])
          try{await player.play(data,name);refused.push(false)}catch(e){refused.push(e instanceof RangeError&&e.message==='unknown voice: '+name)}
        player.stop();
        return {made,counts,refused};
    })()"""
    assert js_call('studio-audio.js', expression, PLAYBACK_PLAN) == {
        'made': [['MonoSynth', {'envelope': {'decay': 1.2}, 'volume': -12}], ['Synth', {'volume': -12, 'oscillator': {'type': 'sine'}}]],
        'counts': [2, 2], 'refused': [True] * 5}


def test_audio_player_plays_tracks_together_and_skips_rests():
    """🎚 A note may name its own ``voice`` and ``track``: one instrument per track and voice is built (two tracks on one voice
    do not share a monophonic synth), each note goes to its own, and they are disposed together. A rest (``note`` null)
    schedules nothing but still counts towards where playback ends."""
    expression = """await(async()=>{
        const made=[],calls=[];let disposed=0,ended=0;
        const instrument=name=>class{constructor(){made.push(name)}toDestination(){return this}
          triggerAttackRelease(note,duration,time){calls.push([name,note,duration,Math.round((time-10.05)*1e6)])}dispose(){disposed++}};
        const frames=[];globalThis.requestAnimationFrame=f=>frames.push(f);globalThis.cancelAnimationFrame=()=>{};
        const context={currentTime:10.05};
        const tone={start:async()=>{},now:()=>10,getContext:()=>({rawContext:context}),Synth:instrument('Synth'),Sampler:instrument('Sampler'),Kit:instrument('Kit'),
          voices:{piano:{instrument:'Sampler',options:{}},drums:{instrument:'Kit',options:{}}}};
        const player=m.createAudioPlayer(async()=>tone,undefined,4000,{end:()=>ended++},{gateRatio:1});
        const count=await player.play(data,'piano');
        context.currentTime=10.05+1.74;frames.shift()();const before=ended;
        context.currentTime=10.05+1.75;frames.shift()();
        const silent=await player.play([{note:null,start_us:0,duration_us:1}],'missing');
        let refused=false;try{await player.play([{note:'C4',voice:'missing',start_us:0,duration_us:1}])}catch(e){refused=e instanceof RangeError}
        return {made,calls,count,disposed,ended:[before,ended],silent,refused};
    })()"""
    plan = [{'note': 'C4', 'start_us': 0, 'duration_us': 500000}, {'note': None, 'start_us': 500000, 'duration_us': 250000},
            {'note': 'C2', 'voice': 'drums', 'start_us': 0, 'duration_us': 250000}, {'note': 'E4', 'start_us': 750000, 'duration_us': 250000},
            {'note': 440, 'voice': None, 'start_us': 250000, 'duration_us': 250000}, {'note': None, 'voice': 'drums', 'start_us': 1000000, 'duration_us': 750000},
            {'note': 'G4', 'track': 1, 'start_us': 0, 'duration_us': 250000}, {'note': 'A4', 'track': 1, 'voice': 'piano', 'start_us': 250000, 'duration_us': 250000}]
    assert js_call('studio-audio.js', expression, plan) == {
        'made': ['Sampler', 'Kit', 'Sampler'], 'count': 6, 'disposed': 3, 'ended': [0, 1], 'silent': 0, 'refused': True,
        'calls': [['Sampler', 'C4', 0.5, 0], ['Kit', 'C2', 0.25, 0], ['Sampler', 'E4', 0.25, 750000], ['Sampler', 440, 0.25, 250000],
                  ['Sampler', 'G4', 0.25, 0], ['Sampler', 'A4', 0.25, 250000]]}


def test_audio_player_waits_for_a_sampled_voice_to_load():
    """🎸 A sampled voice plays only after the module's ``loaded()``; a stop while it loads schedules nothing, a failed load
    is the caller's error and a load that never ends is bounded like the start."""
    expression = """await(async()=>{
        const calls=[];let release;
        const Sampler=class{toDestination(){return this}triggerAttackRelease(...a){calls.push(a)}dispose(){}};
        const tone={start:async()=>{},now:()=>10,Synth:Sampler,Sampler,voices:{guitar:{instrument:'Sampler',options:{}}},
          loaded:()=>new Promise(resolve=>{release=resolve})};
        const player=m.createAudioPlayer(async()=>tone,undefined,40);
        const pending=player.play(data,'guitar');
        await new Promise(r=>setTimeout(r,5));
        const before=calls.length;release();
        const count=await pending;
        const stopped=player.play(data,'guitar');await new Promise(r=>setTimeout(r,5));player.stop();
        const cancelled=await stopped;
        tone.loaded=async()=>{throw new Error('sample 404')};
        let failed;try{await player.play(data,'guitar')}catch(e){failed=e.message}
        tone.loaded=()=>new Promise(()=>{});
        let bounded;try{await player.play(data,'guitar')}catch(e){bounded=e.message}
        return {before,count,cancelled,failed,bounded,calls:calls.length};
    })()"""
    assert js_call('studio-audio.js', expression, PLAYBACK_PLAN) == {
        'before': 0, 'count': 2, 'cancelled': None, 'failed': 'sample 404', 'bounded': 'audio load timeout', 'calls': 2}


def test_audio_player_rejects_invalid_gate_ratios_before_loading_audio():
    expression = """await(async()=>{
        let loaded=0,prepared=0;
        const invalid=[null,true,false,'1',0,-0.1,1.01,NaN,Infinity,-Infinity];
        const rejected=invalid.map(gateRatio=>{
            try {
                m.createAudioPlayer(async()=>{loaded++},()=>{prepared++},4000,{}, {gateRatio});
                return false;
            } catch {return true}
        });
        return {rejected,loaded,prepared};
    })()"""
    assert js_call('studio-audio.js', expression, None) == {
        'rejected': [True] * 10, 'loaded': 0, 'prepared': 0,
    }


def test_audio_player_keeps_an_already_articulated_duration_and_numeric_pitch():
    """A model's 212.5 ms note must not be shortened a second time to 180.625 ms."""
    expression = """await(async()=>{
        const calls=[],tone={start:async()=>{},now:()=>10,Synth:class{
            toDestination(){return this}triggerAttackRelease(...args){calls.push(args)}dispose(){}
        }};
        const player=m.createAudioPlayer(async()=>tone,undefined,4000,{}, {gateRatio:1});
        await player.play(data);player.stop();return calls;
    })()"""
    plan = [{'note': 293.66, 'start_us': 0, 'duration_us': 212500}]
    assert js_call('studio-audio.js', expression, plan) == [[293.66, 0.2125, 10.05]]


@pytest.mark.parametrize('gate_ratio', [0.5, 0.85, 1])
def test_audio_player_position_and_end_follow_full_score_time_during_rests(gate_ratio):
    """The cursor uses the audio clock through silence; the last slot is never shortened by the gate."""
    # Deliberately not ordered: completion belongs to the maximum note end, not the last array entry.
    plan = [
        {'note': 'E4', 'start_us': 2000000, 'duration_us': 1000000},
        {'note': 'C4', 'start_us': 250000, 'duration_us': 500000},
        {'note': 'D4', 'start_us': 1250000, 'duration_us': 250000},
    ]
    expression = """await(async()=>{
        let at=10,disposed=0,ended=0,serial=0;const frames=new Map(),seen=[];
        globalThis.requestAnimationFrame=f=>{frames.set(++serial,f);return serial};
        globalThis.cancelAnimationFrame=id=>frames.delete(id);
        const tone={start:async()=>{},now:()=>10,
            getContext:()=>({rawContext:{get currentTime(){return at}}}),
            Synth:class{toDestination(){return this}triggerAttackRelease(){}dispose(){disposed++}}
        };
        const player=m.createAudioPlayer(async()=>tone,undefined,4000,{
            position:s=>seen.push(s===null?null:Math.round(s*100)/100),
            end:()=>{ended++},
        },{gateRatio:data.gateRatio});
        const count=await player.play(data.plan),states=[];
        for(const offset of [-0.01,0,0.24,0.25,0.5,0.75,1,1.25,1.49,1.5,2,2.85,2.99,3]){
            at=10.05+offset;
            const [id,callback]=frames.entries().next().value;
            frames.delete(id);callback();
            states.push({ended,disposed});
        }
        player.stop();
        return {count,seen,states,frames:frames.size,ended,disposed};
    })()"""
    result = js_call('studio-audio.js', expression, {'gateRatio': gate_ratio, 'plan': plan})
    assert result == {
        'count': 3,
        'seen': [0, 0.24, 0.25, 0.5, 0.75, 1, 1.25, 1.49, 1.5, 2, 2.85, 2.99, None],
        'states': [{'ended': 0, 'disposed': 0}] * 13 + [{'ended': 1, 'disposed': 1}],
        'frames': 0, 'ended': 1, 'disposed': 1,
    }


def test_audio_player_restart_ignores_old_position_and_end_callbacks():
    expression = """await(async()=>{
        let now=10,at=10.05,disposed=0,ended=0;const frames=[],seen=[];
        globalThis.requestAnimationFrame=f=>{frames.push(f);return frames.length};
        // Run the cancelled callback too: a queued frame from the old play must be harmless.
        globalThis.cancelAnimationFrame=()=>{};
        const tone={start:async()=>{},now:()=>now,
            getContext:()=>({rawContext:{get currentTime(){return at}}}),
            Synth:class{toDestination(){return this}triggerAttackRelease(){}dispose(){disposed++}}
        };
        const player=m.createAudioPlayer(async()=>tone,undefined,4000,{
            position:s=>seen.push(s===null?null:Math.round(s*100)/100),end:()=>{ended++},
        },{gateRatio:1});
        await player.play(data);frames.shift()();
        const stale=frames.shift();player.stop();
        now=20;at=20.05;await player.play(data);
        stale();const afterStale={seen:[...seen],ended,disposed};
        frames.shift()();at=20.55;frames.shift()();
        return {afterStale,seen,ended,disposed,frames:frames.length};
    })()"""
    result = js_call('studio-audio.js', expression, PLAYBACK_PLAN)
    assert result == {
        'afterStale': {'seen': [0, None], 'ended': 0, 'disposed': 1},
        'seen': [0, None, 0, None], 'ended': 1, 'disposed': 2, 'frames': 0,
    }


def test_timeline_is_utc_ordered_even_across_local_dates():
    rows=[{'id':'ny','title':'NY','zone':'America/New_York','utc_ms':1793512800000},
          {'id':'jp','title':'JP','zone':'Asia/Tokyo','utc_ms':1793509200000}]
    expected=u.timeline_events(rows)
    assert [r['id'] for r in expected]==['jp','ny']
    assert [r['id'] for r in js_call('timeline.js','m.timelineEvents(data)',rows)]==['jp','ny']
    assert u.timeline_wall_to_utc('2026-11-03T12:00','Asia/Tokyo')==1793674800000
    assert u.timeline_wall_to_utc('2039-12-31T23:59','UTC')==2208988740000
    assert u.timeline_wall_to_utc('2026-11-01T01:30','America/New_York',fold=1)-u.timeline_wall_to_utc('2026-11-01T01:30','America/New_York',fold=0)==3600000
    for wall,zone in [('2026-03-08T02:30','America/New_York'),('2026-11-01T01:30','America/New_York'),('2026-02-30T12:00','Asia/Tokyo')]:
        with pytest.raises(ValueError):u.timeline_wall_to_utc(wall,zone)
    cases=[[wall,zone,fold] for wall,zone in [('2026-11-03T12:00','Asia/Tokyo'),('2026-11-01T01:30','America/New_York'),('2026-04-05T01:45','Australia/Lord_Howe')] for fold in (0,1)]
    assert js_call('timeline.js','data.map(c=>m.wallToUtc(...c))',cases)==[u.timeline_wall_to_utc(w,z,fold=f) for w,z,f in cases]
    for rows in [[{'id':'x','title':'x','zone':'../UTC','utc_ms':1793674800000}],[{'id':'x','title':'x','zone':'UTC','utc_ms':True}]]:
        with pytest.raises(ValueError):u.timeline_events(rows)


def test_optional_audio_not_in_default_shared_modules_and_no_runtime_network_in_games():
    assert not any('tone-studio.min.js' in path for path in u.example_pages())
    assert 'tone-studio.min.js' not in u.play_document()
    for name in ('play.js','timeline.js'):
        for forbidden in ('fetch(', 'localStorage', 'sessionStorage', 'XMLHttpRequest'):
            assert forbidden not in u.js_modules()[name]


INVENTORY = Path(__file__).resolve().parents[1] / 'docs' / 'flutter-migration-inventory.json'


def inventory_rows(data):
    yield from data['non_catalogue_files']
    for rows in data['other_sources'].values():
        yield from rows


def test_the_migration_inventory_is_pinned_complete_and_honest():
    inventory_statuses = {'successor', 'partial', 'not_absorbed', 'pending', 'proposed_retirement', 'unreviewed'}
    data = json.loads(INVENTORY.read_text(encoding='utf-8'))
    assert data['schema'] == 'pswb-flutter-migration/2' and len(data['source_commit']) == 40
    assert data['repository'] == 'myon-bioinformatics/flutter_navigation_basic'
    rows = list(inventory_rows(data))
    assert {row['status'] for row in rows} | {group['status'] for group in data['catalogues'].values()} <= inventory_statuses
    assert len({row['path'] for row in rows}) == len(rows), 'a file is listed once'
    assert all(len(row['sha256']) == 64 for row in rows)
    assert data['dart_files'] == len(data['non_catalogue_files']) + sum(group['files'] for group in data['catalogues'].values()) == 2756
    counts = {}
    for row in list(data['non_catalogue_files']) + [r for rows in data['other_sources'].values() for r in rows]:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    assert data['status_counts_outside_catalogues'] == dict(sorted(counts.items()))
    assert (data['navigation_api_ui_view_files'], data['navigation_api_ui_view_shapes']) == (594, 1), 'the 594 per-pattern views share one heuristic shape, not an equivalence proof'
    dispositions = [(row['path'], row) for row in rows] + list(data['catalogues'].items())
    waiting = [name for name, row in dispositions if row['status'] in ('pending', 'unreviewed', 'proposed_retirement')]
    assert waiting and data['archive_ready'] is False, 'archiving stays blocked while something is waiting for a decision'
    for name, row in dispositions:
        assert row['status'] not in ('successor', 'partial') or row['target'], name
        assert row['status'] not in ('not_absorbed', 'proposed_retirement', 'pending', 'unreviewed') or row['remaining'], name


def test_every_function_the_inventory_names_as_a_successor_exists():
    data = json.loads(INVENTORY.read_text(encoding='utf-8'))
    named = set()
    for row in list(inventory_rows(data)) + list(data['catalogues'].values()):
        if row['status'] in ('successor', 'partial') and row['target']:
            for part in row['target'].split(', '):
                part = part.split(' (')[0].strip()
                if part.replace('_', '').isalnum() and part.islower() and ' ' not in part:
                    named.add(part)
    assert {'screen_view', 'pattern_run', 'parse_curl', 'junit_inspect'} <= named
    assert not [name for name in sorted(named) if not hasattr(u, name)], 'a target that is not a function of pysaiyanweboo.py'


@pytest.mark.parametrize('status', [None, 'pending', 'unreviewed', 'proposed_retirement', 'successor'])
def test_catalogue_only_inventory_never_authorizes_archiving(tmp_path, monkeypatch, status):
    from tools import flutter_migration_inventory as migration

    # No ordinary file or tool blocker can mask an omitted catalogue group.
    source = tmp_path / 'lib' / 'features' / 'example_patterns' / 'view.dart'
    source.parent.mkdir(parents=True)
    source.write_text('class Example {}\n', encoding='utf-8')
    for args in (['init'], ['add', 'lib'],
                 ['-c', 'user.name=Inventory test', '-c', 'user.email=inventory@example.invalid',
                  'commit', '-m', 'Catalogue fixture']):
        subprocess.run(['git', '-C', str(tmp_path), *args], check=True, capture_output=True)
    if status is not None:
        monkeypatch.setitem(migration.CATALOGUE_GROUPS, 'example_patterns',
                            (status, 'screen_view' if status == 'successor' else None,
                             'Explicit decision still required'))
    data = migration.inventory(tmp_path)
    assert list(inventory_rows(data)) == []
    assert data['status_counts_outside_catalogues'] == {}
    assert data['catalogues']['example_patterns']['status'] == (status or 'unreviewed')
    assert data['dart_files'] == data['catalogues']['example_patterns']['files'] == 1
    assert data['archive_ready'] is False
    assert 'Merge and publish successor pages, then obtain archive approval' in data['archive_blockers']


@pytest.mark.parametrize('names', [('dart.yml', 'flutter-pages.yml'), ('ci.yml', 'pages.yml'),
                                   ('dart.yml', 'flutter-pages.yml', 'ci.yml', 'pages.yml')])
def test_workflow_rename_keeps_disposition_and_actual_identity(tmp_path, names):
    from tools import flutter_migration_inventory as migration
    import hashlib

    folder = tmp_path / '.github' / 'workflows'
    folder.mkdir(parents=True)
    contents = {name: f'name: {name}\non: workflow_dispatch\n' for name in (*names, 'unknown.yml')}
    for name, content in contents.items():
        (folder / name).write_text(content, encoding='utf-8')
    for args in (['init'], ['add', '.github'],
                 ['-c', 'user.name=Inventory test', '-c', 'user.email=inventory@example.invalid',
                  'commit', '-m', 'Workflow fixture']):
        subprocess.run(['git', '-C', str(tmp_path), *args], check=True, capture_output=True)
    data = migration.inventory(tmp_path)
    rows = {Path(row['path']).name: row for row in data['other_sources']['workflows']}
    assert set(rows) == set(contents)
    for name in names:
        row = rows[name]
        assert row['path'] == f'.github/workflows/{name}'
        assert row['sha256'] == hashlib.sha256(contents[name].encode()).hexdigest()
        assert row['status'] == 'proposed_retirement' and row['target'] is None
        assert row['remaining'] == ('Flutter analyze and test' if name in ('dart.yml', 'ci.yml')
                                    else 'Publishes the Flutter web build')
    assert rows['unknown.yml']['status'] == 'unreviewed'
    assert data['status_counts_outside_catalogues'] == {'proposed_retirement': len(names), 'unreviewed': 1}
    assert data['archive_ready'] is False


# ═══ 🧾 migration inventory ═══════════════════════════════════════════════════════════════════════════════
# Regression cases for the inventory's heuristic, not a Dart equivalence checker.

_spec = importlib.util.spec_from_file_location(
    'flutter_inventory', Path(__file__).resolve().parents[1] / 'tools/flutter_migration_inventory.py')
_inventory = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_inventory)
shape = _inventory._shape


class DartShapeTests(unittest.TestCase):
    def test_plain_quoting_styles(self):
        sources = ["var x = 'hello';", 'var x = "world";',
                   "var x = '''first\nsecond''';", 'var x = """first\nsecond""";']
        self.assertEqual(len({shape(source) for source in sources}), 1)

    def test_escaped_quotes_and_backslashes(self):
        for literal in [r"'it\'s'", r'"quote\" and \\"', r"'''a\'''b'''", r'"""a\"""b"""']:
            with self.subTest(literal=literal):
                self.assertEqual(shape('var x = ' + literal + ';'), shape("var x = 'plain';"))

    def test_raw_strings_have_no_interpolation_or_escapes(self):
        for literal in [r"r'$thing\'", r'r"${call()}\"', "r'''a\n$b'''", 'r"""${x}\ny"""']:
            with self.subTest(literal=literal):
                self.assertEqual(shape('var x = ' + literal + ';'), shape("var x = 'plain';"))

    def test_comment_forms(self):
        base = 'var x = 1; var y = 2;'
        variants = ['// intro\n' + base, 'var x = 1; // trailing\nvar y = 2;',
                    'var /* outer /* nested */ done */ x = 1; var y = 2;',
                    'var x = 1; /* multiline\ncomment */ var y = 2;']
        for source in variants:
            self.assertEqual(shape(base), shape(source))

    def test_comment_markers_inside_strings(self):
        for literal in ["'https://a/*b*/'", '"// not comment"', "'''first\n//not comment\n/* still string */'''", '"""first\n//not comment\n"""']:
            self.assertEqual(shape('var x = ' + literal + '; next();'), shape("var x = 'label'; next();"))

    def test_interpolation_labels_are_ignored_but_expressions_remain(self):
        self.assertEqual(shape("'Pattern1: $message'"), shape('"Pattern2: ${message}"'))
        self.assertNotEqual(shape("'$message'"), shape("'$other'"))
        self.assertNotEqual(shape("'${a + b}'"), shape("'${a - b}'"))
        self.assertNotEqual(shape("'$message'"), shape("'message'"))

    def test_nested_interpolation_strings_braces_and_comments(self):
        self.assertEqual(shape('"${render("}", {\'key\': item}) /* } */}"'),
                         shape("'''${render('label', {'label': item})}'''"))
        self.assertNotEqual(shape('"${render("${first}")}"'), shape('"${render("${second}")}"'))

    def test_interpolation_order_and_multiplicity(self):
        self.assertNotEqual(shape("'$a $b'"), shape("'$b $a'"))
        self.assertNotEqual(shape("'$a $a'"), shape("'$a'"))

    def test_comments_do_not_join_tokens(self):
        self.assertEqual(shape('foo/**/bar'), shape('foo bar'))
        self.assertNotEqual(shape('foo/**/bar'), shape('foobar'))
        self.assertNotEqual(shape('a + /* gap */ + b'), shape('a ++ b'))

    def test_template_normalization_is_deliberately_not_equivalence(self):
        self.assertEqual(shape('Pattern1Result(12)'), shape('Pattern2Result(34)'))
        self.assertEqual(shape("'${value + 1}'"), shape("'${value + 2}'"))
        self.assertNotEqual(shape('sha256(value)'), shape('sha512(value)'))
        self.assertNotEqual(shape('fooPattern12(value)'), shape('fooPattern34(value)'))
        self.assertNotEqual(shape('value + N'), shape('value + 1'))

    def test_unterminated_constructs_fail(self):
        for source in ["'unterminated", '"unterminated', "'''unterminated", '/* unfinished', '"${call()"']:
            with self.subTest(source=source), self.assertRaises(ValueError):
                shape(source)


# ═══ 📸 capture matrix ════════════════════════════════════════════════════════════════════════════════════
# capture_matrix: representative Flutter pages by emoji, and a viewer for multi-browser captures.

sys.path.insert(0, str(ROOT / "tools"))
import capture_matrix as cm  # noqa: E402
import pysaiyanweboo  # noqa: E402

PAGES = pysaiyanweboo.example_data("flutter-pages")
# BrowserTestKit adapters/flutter-*.json (contract shared by fixture, not by import).
BTK_ADAPTERS = {"flutter-home": "/", "flutter-hub": "/hub", "flutter-clipboard-shelf": "/core/clipboard-shelf",
                "flutter-now-timeline": "/tools/time/now-timeline", "flutter-photo-studio": "/tools/media/photo-studio",
                "flutter-http-request-draft": "/tools/http/request-draft", "flutter-ui-showcase": "/examples/ui-showcase",
                "flutter-counter": "/examples/counter-playground", "flutter-screen1": "/screen1"}


def report(**extra):
    base = {"schema": "btk-browser-matrix/1", "reference": "Linux-chromium-desktop",
            "pages": ["flutter-home", "flutter-hub"], "envs": ["Linux-chromium-desktop", "macOS-webkit-iphone"],
            "cells": [{"page": "flutter-home", "env": "Linux-chromium-desktop", "difference": {"rgb_mae": 0}},
                      {"page": "flutter-home", "env": "macOS-webkit-iphone", "difference": {"rgb_mae": 12.34}},
                      {"page": "flutter-hub", "env": "Linux-chromium-desktop", "difference": {"rgb_mae": 0}}]}
    return {**base, **extra}


def test_page_table_is_the_btk_page_set_and_a_valid_route_table():
    assert PAGES["schema"] == "pswb-flutter-pages/1"
    rows = pysaiyanweboo.route_table(PAGES["pages"])
    assert {p["adapter"]: p["route"] for p in PAGES["pages"]} == BTK_ADAPTERS
    assert [r["identity"] for r in rows][:3] == ["\U0001F3E0", "\U0001F5FA", "\U0001F4CB"]
    for page in PAGES["pages"]:
        assert page["url"] == PAGES["base_url"] + "#" + page["route"]


def test_viewer_sections_open_by_emoji_without_javascript():
    data = report(cells=[
        {"page": "flutter-home", "env": "Linux-chromium-desktop", "difference": {"rgb_mae": 0}},
        {"page": "flutter-home", "env": "macOS-webkit-iphone", "difference": {"rgb_mae": 12.34},
         "observation": {"verdict": "fail", "build": "a" * 40}},
        {"page": "flutter-hub", "env": "Linux-chromium-desktop", "difference": {"rgb_mae": 0},
         "observation": {"verdict": "pass", "build": None}},
    ])
    page = cm.viewer(PAGES, data)
    assert '<section id="/hub" class="ui-panel">' in page and '<section id="/" class="ui-panel">' in page
    assert 'href="#/hub" data-ui-go="\U0001F5FA\ufe0f"' in page and 'id="ui-route-table"' in page
    assert '<script src' not in page  # route links work from file:// without the navigation module
    assert 'src="./tiles/flutter-home/macOS-webkit-iphone.png"' in page and "MAE 12.3" in page
    assert '<li class="is-fail">' in page and "fail \u00b7 build " + "a" * 12 in page
    # 7 pages without cells (both environments) plus the hub on iPhone; the reference column keeps its marker.
    assert page.count('class="is-missing"') == 8 and page.count('class="is-missing is-reference"') == 7
    assert 'class="is-reference"' in page and ".ui-matrix-tiles{" in page and 'rel="stylesheet"' not in page
    assert "https://myon-bioinformatics.github.io/flutter_navigation_basic/#/screen1" in page


def test_viewer_escapes_and_embeds_css():
    pages = {"pages": [{"route": "/x", "key": "<b>", "label": "<i>", "adapter": "a<b", "url": "https://e.test/#/x"}]}
    page = cm.viewer(pages, report(pages=["a<b"], cells=[]), theme="modern")
    assert "<b>" not in page.split("</head>")[1].split('<fieldset')[0] and "&lt;i&gt;" in page
    assert ".ui-matrix:has(" in page and '<body data-ui-theme="modern">' in page


def test_viewer_preserves_btk_observations_for_missing_screenshots():
    data = report(cells=[{"page": "flutter-home", "env": "Linux-chromium-desktop",
                          "observation": {"verdict": "pass", "build": "a" * 40}}],
                  missing=[{"page": "flutter-home", "env": "macOS-webkit-iphone",
                            "observation": {"verdict": "fail", "build": "b" * 40}},
                           {"page": "flutter-hub", "env": "macOS-webkit-iphone", "observation": None}])
    page = cm.viewer(PAGES, data)
    assert '<li class="is-missing is-fail">' in page
    assert 'no screenshot<br>fail · build ' + "b" * 12 in page
    assert 'pass · build ' + "a" * 12 in page
    assert 'src="./tiles/flutter-home/macOS-webkit-iphone.png"' not in page
    assert page.count('fail · build ') == 1
    assert 'class="is-missing"' in page


def test_viewer_does_not_infer_verdict_from_pixel_difference():
    page = cm.viewer(PAGES, report())
    assert "MAE 12.3" in page
    assert 'class="is-fail"' not in page
    assert " · build " not in page


def test_matrix_css_defaults_are_on_the_8px_grid():
    # Defaults only: layout presets (pysaiyanweboo.EXAMPLES["layout-presets"]) may switch to other values.
    import re
    css = pysaiyanweboo.css_source("matrix.css")
    sizes = [int(v) for v in re.findall(r"(?<![\d.])(\d+)px", css) if v not in ("1", "2")]  # borders/outlines
    assert sizes and all(v % 8 == 0 for v in sizes) and "rem" not in css.replace(".8rem", "")


@pytest.mark.parametrize("change", [
    {"report": {"schema": "other"}}, {"theme": "dark"}, {"tiles_base": "https://cdn"}, {"tiles_base": "a\"b"},
    {"pages": {"pages": [{"route": "/x", "key": "k", "adapter": "a", "url": "http://insecure/"}]}},
    {"pages": {"pages": [{"route": "/x", "key": "k", "url": "https://e/"}]}},
    {"pages": {"pages": [{"route": "/x", "key": "k", "adapter": "a", "url": "https://e/"},
                         {"route": "/y", "key": "j", "adapter": "a", "url": "https://e/"}]}},
    {"pages": {"pages": [{"route": "/x", "key": "k", "adapter": "a", "url": "https://e/"},
                         {"route": "/x", "key": "j", "adapter": "b", "url": "https://e/"}]}},
    {"pages": {"rows": []}},
])
def test_viewer_rejects_bad_inputs(change):
    args = {"pages": PAGES, "report": report(), **change}
    with pytest.raises(ValueError):
        cm.viewer(args.pop("pages"), args.pop("report"), **args)


def test_cli_writes_a_page_or_exits_2(tmp_path):
    (tmp_path / "report.json").write_text(json.dumps(report()), encoding="utf-8")
    (tmp_path / "pages.json").write_text(json.dumps(PAGES), encoding="utf-8")
    run = cli_args.run_cli(ROOT / "tools/capture_matrix.py", "--pages", tmp_path / "pages.json", "--report", tmp_path / "report.json",
                           python_options=("-S",), cwd=tmp_path)
    assert run.returncode == 0 and run.stdout.startswith("<!doctype html>") and "<style>" in run.stdout
    retired = cli_args.run_cli(ROOT / "tools/capture_matrix.py", "--pages", tmp_path / "pages.json",
                               "--report", tmp_path / "report.json", "--dataset", tmp_path / "old.json",
                               python_options=("-S",), cwd=tmp_path)
    assert retired.returncode == 2 and "unrecognized arguments: --dataset" in retired.stderr
    (tmp_path / "bad.json").write_text('{"schema": "x"}', encoding="utf-8")
    bad = cli_args.run_cli(ROOT / "tools/capture_matrix.py", "--pages", tmp_path / "bad.json", "--report", tmp_path / "report.json",
                           python_options=("-S",))
    assert bad.returncode == 2 and "expected schema pswb-flutter-pages/1" in bad.stderr


def test_capture_matrix_rejects_retired_ironmate_schema(tmp_path):
    old_report = dict(report(), schema="ironmate-browser-matrix/1")
    with pytest.raises(ValueError, match="btk-browser-matrix/1"):
        cm.viewer(PAGES, old_report)
    (tmp_path / "report.json").write_text(json.dumps(old_report), encoding="utf-8")
    (tmp_path / "pages.json").write_text(json.dumps(PAGES), encoding="utf-8")
    run = cli_args.run_cli(ROOT / "tools/capture_matrix.py", "--pages", tmp_path / "pages.json", "--report", tmp_path / "report.json",
                            python_options=("-S",), cwd=tmp_path)
    assert run.returncode == 2 and "expected schema btk-browser-matrix/1" in run.stderr


def test_viewer_has_a_live_layout_switch_labelled_by_sweep_candidates():
    page = cm.viewer(PAGES, report())
    assert '<fieldset class="ui-layout-switch"><legend>Tile layout</legend>' in page
    assert 'name="ui-layout" value="grid8" checked' in page and 'value="compact"' in page
    assert 'body:has(input[name="ui-layout"][value="wide"]:checked){--ui-matrix-col:240px' in page
    candidates = {"schema": "pswb-layout-candidates/1",
                  "presets": {"grid8": {"passed": [320, 1280], "failed": []}, "wide": {"passed": [1280], "failed": [320]}}}
    labelled = cm.viewer(PAGES, report(), candidates=candidates)
    assert "ok at 320px, 1280px" in labelled and "ok at 1280px; check at 320px" in labelled and "not checked" in labelled


if __name__ == "__main__":
    unittest.main()

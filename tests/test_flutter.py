"""🦋 Flutter successors: the successor studios' tools."""

import random
from pathlib import Path

import pytest

import pysaiyanweboo as u
from pswlib import site as sitelib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import play   # 🎮 #710: the Play studio and the zoned timeline live in pswlib/play.py
from support import node26, node_value

ROOT = Path(__file__).resolve().parents[1]


# ═══ 🦋 successor tools ═══════════════════════════════════════════════════════════════════════════════════
# Golden behavior and cross-runtime checks for the Flutter successor tools.

def js_call(module, expression, payload):
    """``expression`` over ``m`` (the module) and ``data`` (the payload) in Node."""
    node26() or pytest.skip('Node 26+ required')
    return node_value(f"const m=await import('./js/{module}');", expression, payload)


def test_garden_golden_rewards_noop_and_replay():
    assert play.play_random(42) == 11355432
    r = play.counter_garden(42, [1] * 20)
    assert r['mask'] == '21040318072b0018'
    assert r['rewards'] == ['⭐', '🎵']
    assert r['value'] == 20 and len(r['cells']) == 16
    assert play.counter_garden(42, [10] * 10) == {**play.counter_garden(42, [10] * 11), 'actions': [10] * 10}
    assert play.counter_garden(42, [1, -1])['value'] == 0
    assert play.counter_garden(42, [])['mask'] == '0000000000000000'
    for seed, actions in [(True, []), (2**32, []), (1, [True]), (1, [2]), (1, [1]*4097), (1, None)]:
        with pytest.raises(ValueError):
            play.counter_garden(seed, actions)


def test_garden_and_quest_cross_runtime():
    rng = random.Random(20261103)
    cases = [[rng.randrange(2**32), [rng.choice([-10,-5,-1,1,5,10]) for _ in range(rng.randrange(150))]] for _ in range(250)]
    assert js_call('play.js', 'data.map(c=>m.counterGarden(...c))', cases) == [play.counter_garden(*c) for c in cases]
    rounds = [[seed, i] for seed in (0, 1, 42, 2**32-1) for i in range(36)]
    assert js_call('play.js', 'data.map(c=>m.ironyRound(...c))', rounds) == [play.irony_round(*c) for c in rounds]
    for seed in (0, 1, 42):
        cards = [play.irony_round(seed, i)['card'] for i in range(60)]
        assert all(a != b for a,b in zip(cards,cards[1:]))
        assert all(len(set(cards[i:i+6])) == 6 for i in range(0,60,6))


def test_quest_replay_rejects_modified_shape():
    cases = [None, {}, {'schema': play.PLAY_SCHEMA, 'seed': 42, 'actions': [], 'answers': [3]},
             {'schema': play.PLAY_SCHEMA, 'seed': 42, 'actions': [True], 'answers': []},
             {'schema': play.PLAY_SCHEMA, 'seed': 42, 'actions': [], 'answers': [], 'reward': 999}]
    assert js_call('play.js', 'data.map(c=>{try{m.validateReplay(c);return false}catch{return true}})', cases) == [True]*len(cases)


def test_a_page_may_import_the_garden_rules_beside_its_own_play_buttons():
    """🌱 A page that takes only ``randomWord`` / ``counterGarden`` may hold its own ``[data-play]`` buttons: the studio binds its <main> alone."""
    assert js_call('play.js', '(m.bindPlay({querySelectorAll:q=>(data.push(q),[])}),data)', []) == ['main[data-play]']
    assert '<main class="ui-page" data-play>' in play.play_document()


PLAYBACK_PLAN = [
    {"note": "A4", "start_us": 0, "duration_us": 250000},
    {"note": "C5", "start_us": 250000, "duration_us": 250000},
]


def test_score_planning_is_not_owned_by_pswb():
    assert not any(hasattr(u, name) for name in ("studio_audio_plan", "song_arrangement", "song_audio_plan"))
    assert js_call('studio-audio.js', '[typeof m.audioPlan, typeof m.arrangeSong, typeof m.planSong, typeof m.progressionNotes]', None) == ["undefined"] * 4


def test_player_stop_race():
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
    expected=play.timeline_events(rows)
    assert [r['id'] for r in expected]==['jp','ny']
    assert [r['id'] for r in js_call('timeline.js','m.timelineEvents(data)',rows)]==['jp','ny']
    assert play.timeline_wall_to_utc('2026-11-03T12:00','Asia/Tokyo')==1793674800000
    assert play.timeline_wall_to_utc('2039-12-31T23:59','UTC')==2208988740000
    assert play.timeline_wall_to_utc('2026-11-01T01:30','America/New_York',fold=1)-play.timeline_wall_to_utc('2026-11-01T01:30','America/New_York',fold=0)==3600000
    for wall,zone in [('2026-03-08T02:30','America/New_York'),('2026-11-01T01:30','America/New_York'),('2026-02-30T12:00','Asia/Tokyo')]:
        with pytest.raises(ValueError):play.timeline_wall_to_utc(wall,zone)
    cases=[[wall,zone,fold] for wall,zone in [('2026-11-03T12:00','Asia/Tokyo'),('2026-11-01T01:30','America/New_York'),('2026-04-05T01:45','Australia/Lord_Howe')] for fold in (0,1)]
    assert js_call('timeline.js','data.map(c=>m.wallToUtc(...c))',cases)==[play.timeline_wall_to_utc(w,z,fold=f) for w,z,f in cases]
    # Temporal (Baseline newly available 2026-12-14) and the Intl fallback must agree, errors included:
    # hiding the global exercises the path old browsers take.
    probe=js_call('timeline.js',"""(()=>{const run=()=>{const out={values:data.map(c=>m.wallToUtc(...c)),errors:[]};for(const c of [['2026-03-08T02:30','America/New_York',null],['2026-11-01T01:30','America/New_York',null],['2026-02-30T12:00','Asia/Tokyo',null]]){try{m.wallToUtc(...c);out.errors.push(null)}catch(e){out.errors.push(e.message)}}return out};const withTemporal=run(),saved=globalThis.Temporal;globalThis.Temporal=undefined;try{return{temporal:typeof saved,withTemporal,withoutTemporal:run()}}finally{globalThis.Temporal=saved}})()""",cases)
    assert probe['temporal']=='object'
    assert probe['withTemporal']==probe['withoutTemporal']
    assert probe['withTemporal']['values']==[play.timeline_wall_to_utc(w,z,fold=f) for w,z,f in cases]
    assert probe['withTemporal']['errors']==['this local time does not exist in that zone',
                                              'this local time occurs twice; choose Earlier or Later','invalid date']
    for rows in [[{'id':'x','title':'x','zone':'../UTC','utc_ms':1793674800000}],[{'id':'x','title':'x','zone':'UTC','utc_ms':True}]]:
        with pytest.raises(ValueError):play.timeline_events(rows)


def test_optional_audio_not_in_default_shared_modules_and_no_runtime_network_in_games():
    assert not any('tone-studio.min.js' in path for path in sitelib.example_pages())
    assert 'tone-studio.min.js' not in play.play_document()
    for name in ('play.js','timeline.js'):
        for forbidden in ('fetch(', 'localStorage', 'sessionStorage', 'XMLHttpRequest'):
            assert forbidden not in sourceslib.js_modules()[name]

def test_prepared_samples_share_tone_clock_and_release_on_end_stop_or_failure():
    """Prepared samples use the same exact start, not a guessed second clock."""
    expression = """await(async()=>{
      let at=10,ended=0,release=0,notes=[],samples=[],seen=[],frames=[],order=[];
      const clock={get currentTime(){return at}};
      globalThis.requestAnimationFrame=f=>(frames.push(f),frames.length);
      globalThis.cancelAnimationFrame=()=>{};
      const tone={start:async()=>order.push('start'),loaded:async()=>order.push('loaded'),now:()=>10,
        getContext:()=>({rawContext:clock}),Synth:class{toDestination(){return this}
          triggerAttackRelease(...a){notes.push(a)}dispose(){}}};
      const prepared=[{start_us:125000,duration_us:750000,schedule:(given,when,duration)=>{
        if(given!==clock)throw Error('second clock');order.push('sample');samples.push([when,duration]);return()=>release++}}];
      const p=m.createAudioPlayer(async()=>tone,undefined,4000,{position:s=>seen.push(s===null?null:Math.round(s*1000)),end:()=>ended++},{gateRatio:1});
      const count=await p.play(data,undefined,prepared);
      for(const t of [10.05,10.55,10.93]){at=t;frames.shift()?.()}
      const finished={count,release,ended,notes:[...notes],samples:[...samples],seen:[...seen],order:[...order]};
      const q=m.createAudioPlayer(async()=>tone);await q.play([],undefined,prepared);q.stop();frames.shift()?.();
      const releasedAfterStop=release;
      let resolve;const pendingPlayer=m.createAudioPlayer(()=>new Promise(r=>resolve=r));
      const pending=pendingPlayer.play([],undefined,prepared);pendingPlayer.stop();resolve(tone);
      const cancelled=await pending;
      let failure=false;const fail=m.createAudioPlayer(async()=>tone);
      try{await fail.play([],undefined,[...prepared,{start_us:0,duration_us:1,schedule(){throw Error('sample failure')}}])}
      catch(error){failure=error.message==='sample failure'}
      let invalid=0;for(const e of [{...prepared[0],start_us:-1},{...prepared[0],duration_us:0},{...prepared[0],duration_us:NaN},{...prepared[0],schedule:null}]){
        try{await p.play([],undefined,[e])}catch(error){if(error instanceof RangeError)invalid++}}
      return{finished,releasedAfterStop,release,cancelled,failure,invalid};
    })()"""
    result = js_call('studio-audio.js', expression, PLAYBACK_PLAN)
    assert result == {
        'finished': {'count': 3, 'release': 1, 'ended': 1,
                     'notes': [['A4', 0.25, 10.05], ['C5', 0.25, 10.3]],
                     'samples': [[10.175, 0.75]], 'seen': [0, 500, None],
                     'order': ['start', 'loaded', 'sample']},
        'releasedAfterStop': 2, 'release': 3, 'cancelled': None, 'failure': True, 'invalid': 4,
    }

def test_prepared_sample_cleanup_survives_observer_and_synth_disposal_errors():
    expression = """await(async()=>{
      const frames=[];globalThis.requestAnimationFrame=f=>(frames.push(f),frames.length);globalThis.cancelAnimationFrame=()=>{};
      const clock={currentTime:10.05},counts={dispose:0,release:0};
      const tone={start:async()=>{},now:()=>10,getContext:()=>({rawContext:clock}),Synth:class{
        toDestination(){return this}triggerAttackRelease(){}dispose(){counts.dispose++;throw Error('dispose failed')}}};
      const prepared=[{start_us:0,duration_us:250000,schedule:()=>()=>{counts.release++;throw Error('release failed')}},
                       {start_us:0,duration_us:500000,schedule:()=>()=>counts.release++}];
      const p=m.createAudioPlayer(async()=>tone,undefined,4000,{position:()=>{throw Error('watch failed')}});
      await p.play(data,undefined,prepared);
      let stopError;try{p.stop()}catch(error){stopError=error.message}
      const stopped={...counts};p.stop();frames.shift()?.();
      const q=m.createAudioPlayer(async()=>tone,undefined,4000,{position:()=>{throw Error('tick failed')}});
      await q.play(data,undefined,prepared);
      let tickError;try{frames.shift()?.()}catch(error){tickError=error.message}
      const ticked={...counts};q.stop();
      return{stopError,tickError,stopped,ticked,counts}
    })()"""
    assert js_call('studio-audio.js', expression, PLAYBACK_PLAN) == {
        'stopError': 'watch failed', 'tickError': 'tick failed',
        'stopped': {'dispose': 1, 'release': 2}, 'ticked': {'dispose': 2, 'release': 4},
        'counts': {'dispose': 2, 'release': 4},
    }

const CHROME_LANGS=["ja","en","fr","es","pt","ar","zh","ru","id","de","sw"],CHROME_TEXT={"field-hint":["入力してください","Enter a value","Saisissez une valeur","Introduce un valor","Digite um valor","أدخل قيمة","请输入内容","Введите значение","Masukkan nilai","Wert eingeben","Weka thamani"],"home":["ホーム","Home","Accueil","Inicio","Início","الرئيسية","首页","Главная","Beranda","Startseite","Mwanzo"],"favorites":["お気に入り","Favorites","Favoris","Favoritos","Favoritos","المفضلة","收藏","Избранное","Favorit","Favoriten","Vipendwa"],"text_like":["テキスト風","Text-like","Style texte","Estilo texto","Estilo texto","نمط نصي","文字风格","Текстовый вид","Gaya teks","Textstil","Mtindo wa maandishi"],"switches":["オン・オフ","On / off","Activer / désactiver","Activar / desactivar","Ligar / desligar","تشغيل / إيقاف","开关","Вкл / выкл","Hidup / mati","Ein / aus","Washa / zima"],"settings":["全体設定","Settings","Réglages","Ajustes","Configurações","الإعدادات","设置","Настройки","Pengaturan","Einstellungen","Mipangilio"],"save":["このページを保存","Save this page","Enregistrer cette page","Guardar esta página","Salvar esta página","حفظ هذه الصفحة","保存此页","Сохранить эту страницу","Simpan halaman ini","Diese Seite speichern","Hifadhi ukurasa huu"],"open":["ファイルを開く","Open a file","Ouvrir un fichier","Abrir un archivo","Abrir um arquivo","فتح ملف","打开文件","Открыть файл","Buka berkas","Datei öffnen","Fungua faili"],"save-load":["保存した JSON から戻す","Restore from a saved JSON","Restaurer depuis un JSON enregistré","Restaurar desde un JSON guardado","Restaurar de um JSON salvo","الاستعادة من JSON محفوظ","从保存的 JSON 恢复","Восстановить из сохранённого JSON","Pulihkan dari JSON tersimpan","Aus gespeichertem JSON wiederherstellen","Rejesha kutoka JSON iliyohifadhiwa"],"fav-empty":["お気に入りはまだありません","No favorites yet","Aucun favori pour le moment","Aún no hay favoritos","Ainda não há favoritos","لا توجد مفضلة بعد","还没有收藏","Избранного пока нет","Belum ada favorit","Noch keine Favoriten","Bado hakuna vipendwa"],"clip-clear":["コピー履歴を消す","Clear the copies","Effacer les copies","Borrar las copias","Apagar as cópias","مسح النسخ","清除复制记录","Очистить копии","Hapus salinan","Kopien löschen","Futa nakala"],"places":["行き先の一覧","Places","Lieux","Lugares","Lugares","الأماكن","地点","Места","Tempat","Orte","Maeneo"],"help":["使い方","How to use","Mode d'emploi","Cómo se usa","Como usar","طريقة الاستخدام","使用方法","Как пользоваться","Cara pakai","Bedienung","Jinsi ya kutumia"],"hint":["ヒント","Hints","Astuces","Pistas","Dicas","تلميحات","提示","Подсказки","Petunjuk","Tipps","Vidokezo"],"screen":["この画面の操作","This screen","Cet écran","Esta pantalla","Esta tela","هذه الشاشة","本屏幕","Этот экран","Layar ini","Dieser Bildschirm","Skrini hii"],"pause":["動きを止める","Pause motion","Arrêter le mouvement","Pausar el movimiento","Pausar o movimento","إيقاف الحركة","暂停动态","Остановить движение","Jeda gerakan","Bewegung anhalten","Simamisha mwendo"],"language":["言語","Language","Langue","Idioma","Idioma","اللغة","语言","Язык","Bahasa","Sprache","Lugha"],"star":["お気に入り","Favorite","Favori","Favorito","Favorito","مفضلة","收藏","В избранное","Favorit","Favorit","Pendwa"],"up":["上へ","Up","Haut","Arriba","Cima","أعلى","上","Вверх","Atas","Hoch","Juu"],"down":["下へ","Down","Bas","Abajo","Baixo","أسفل","下","Вниз","Bawah","Runter","Chini"],"scroll-region":["横スクロール領域へ","Go to horizontal scroll region","Aller à la zone de défilement horizontal","Ir a la zona de desplazamiento horizontal","Ir à área de rolagem horizontal","انتقل إلى منطقة التمرير الأفقي","转到横向滚动区域","Перейти к области горизонтальной прокрутки","Ke area gulir horizontal","Zum horizontalen Scrollbereich","Nenda kwenye eneo la kusogeza kwa mlalo"],"close":["閉じる","Close","Fermer","Cerrar","Fechar","إغلاق","关闭","Закрыть","Tutup","Schließen","Funga"],"theme":["配色","Colors","Couleurs","Colores","Cores","الألوان","颜色","Цвета","Warna","Farben","Rangi"],"own":["このページの色","This page's own","Couleurs de la page","Colores de la página","Cores da página","ألوان الصفحة","页面自带的颜色","Цвета страницы","Warna halaman ini","Farben der Seite","Rangi za ukurasa"],"theme-modern":["モダン","Modern","Moderne","Moderno","Moderno","عصري","现代","Современная","Modern","Modern","Kisasa"],"theme-github-like":["GitHub風","GitHub-like","Style GitHub","Estilo GitHub","Estilo GitHub","نمط GitHub","GitHub 风格","Как GitHub","Gaya GitHub","GitHub-Stil","Mtindo wa GitHub"],"theme-green":["緑","Green","Vert","Verde","Verde","أخضر","绿色","Зелёная","Hijau","Grün","Kijani"],"theme-red":["赤","Red","Rouge","Rojo","Vermelho","أحمر","红色","Красная","Merah","Rot","Nyekundu"],"theme-blue":["青","Blue","Bleu","Azul","Azul","أزرق","蓝色","Синяя","Biru","Blau","Bluu"],"theme-purple":["紫","Purple","Violet","Morado","Roxo","بنفسجي","紫色","Фиолетовая","Ungu","Lila","Zambarau"],"theme-terminal":["端末","Terminal","Terminal","Terminal","Terminal","طرفية","终端","Терминал","Terminal","Terminal","Kituo"],"face-style":["まばたき顔のスタイル","Blinking face style","Style du visage animé","Estilo de cara animada","Estilo do rosto animado","نمط الوجه الوامض","眨眼脸样式","Стиль мигающего лица","Gaya wajah berkedip","Stil des blinzelnden Gesichts","Mtindo wa uso unaopepesa"],"face-style-flat":["平面","Flat","Plat","Plano","Plano","مسطّح","平面风格","Плоское","Datar","Flach","Bapa"],"face-style-solid":["立体","Solid","En relief","En relieve","Em relevo","مجسّم","立体风格","Объёмное","Timbul","Räumlich","Yenye ujazo"],"face":["🫧 まばたき顔の部位","🫧 Blinking face parts","🫧 Parties du visage animé","🫧 Partes de cara animada","🫧 Partes do rosto animado","🫧 أجزاء الوجه الوامض","🫧 眨眼脸部分","🫧 Части мигающего лица","🫧 Bagian wajah berkedip","🫧 Teile des blinzelnden Gesichts","🫧 Sehemu za uso unaopepesa"],"part":["部位","Part","Partie","Parte","Parte","الجزء","部分","Часть","Bagian","Teil","Sehemu"],"part-color":["部位の色","Part color","Couleur de la partie","Color de la parte","Cor da parte","لون الجزء","部分颜色","Цвет части","Warna bagian","Teilfarbe","Rangi ya sehemu"],"part-reset":["既定に戻す","Back to default","Par défaut","Por defecto","Voltar ao padrão","الافتراضي","恢复默认","По умолчанию","Kembali ke bawaan","Standard","Rudisha chaguo-msingi"],"parts-reset":["すべて既定に","All to default","Tout par défaut","Todo por defecto","Tudo ao padrão","الكل إلى الافتراضي","全部恢复默认","Всё по умолчанию","Semua ke bawaan","Alles auf Standard","Zote kwa chaguo-msingi"],"head":["頭","Head","Tête","Cabeza","Cabeça","الرأس","头","Голова","Kepala","Kopf","Kichwa"],"eyes":["目","Eyes","Yeux","Ojos","Olhos","العينان","眼睛","Глаза","Mata","Augen","Macho"],"cheeks":["頬","Cheeks","Joues","Mejillas","Bochechas","الخدان","脸颊","Щёки","Pipi","Wangen","Mashavu"],"mouth":["口","Mouth","Bouche","Boca","Boca","الفم","嘴","Рот","Mulut","Mund","Mdomo"],"blink":["まばたき","Blink","Cligner des yeux","Parpadear","Piscar","رمش","眨眼","Моргнуть","Berkedip","Blinzeln","Pepesa"],"links":["関連リンク","Related links","Liens associés","Enlaces relacionados","Links relacionados","روابط ذات صلة","相关链接","Связанные ссылки","Tautan terkait","Verwandte Links","Viungo vinavyohusiana"],"portfolio":["ポートフォリオ","Portfolio","Portfolio","Portafolio","Portfólio","معرض الأعمال","作品集","Портфолио","Portofolio","Portfolio","Mkusanyiko wa kazi"],"repository":["GitHub リポジトリ","GitHub repository","Dépôt GitHub","Repositorio de GitHub","Repositório no GitHub","مستودع GitHub","GitHub 仓库","Репозиторий GitHub","Repositori GitHub","GitHub-Repository","Hazina ya GitHub"],"door":["ドア to ドア","Door-to-Door","De porte à porte","De puerta en puerta","De porta em porta","من باب إلى باب","门到门","От двери к двери","Dari pintu ke pintu","Von Tür zu Tür","Mlango kwa mlango"],"current":["（いまのページ）"," (current)"," (actuelle)"," (actual)"," (atual)"," (الحالية)","（当前）"," (текущая)"," (saat ini)"," (aktuell)"," (ya sasa)"],"size":["このページの大きさ（HTML）","Size of this page (HTML)","Taille de cette page (HTML)","Tamaño de esta página (HTML)","Tamanho desta página (HTML)","حجم هذه الصفحة (HTML)","本页大小（HTML）","Размер этой страницы (HTML)","Ukuran halaman ini (HTML)","Größe dieser Seite (HTML)","Ukubwa wa ukurasa huu (HTML)"],"now":["いま","now","maintenant","ahora","agora","الآن","现在","сейчас","sekarang","jetzt","sasa"],"in":["あと{0}分","in {0} min","dans {0} min","en {0} min","em {0} min","بعد {0} د","{0} 分钟后","через {0} мин","{0} mnt lagi","in {0} Min.","baada ya dak. {0}"],"spell":["復活の呪文","Restore spell","Formule de reprise","Hechizo de reanudación","Feitiço de retomada","تعويذة الاستئناف","复活咒语","Заклинание возврата","Mantra pemulihan","Wiederherstellungsformel","Uchawi wa kurejesha"],"spell-write":["いまの状態を呪文に","Spell out this browser's state","Écrire l'état de ce navigateur","Escribir el estado de este navegador","Escrever o estado deste navegador","اكتب حالة هذا المتصفح","把当前状态写成咒语","Записать состояние браузера","Tulis keadaan peramban ini","Zustand dieses Browsers aufschreiben","Andika hali ya kivinjari hiki"],"spell-cast":["呪文を唱えて戻す","Cast it to restore","Lancer pour restaurer","Lanzarlo para restaurar","Lançar para restaurar","ألقِها للاستعادة","念咒恢复","Произнести и восстановить","Rapalkan untuk memulihkan","Sprechen und wiederherstellen","Tamka ili kurejesha"],"spell-hiragana":["ひらがな","Hiragana","Hiragana","Hiragana","Hiragana","هيراغانا","平假名","Хирагана","Hiragana","Hiragana","Hiragana"],"spell-kana":["ひらがな＋カタカナ","Hiragana + Katakana","Hiragana + Katakana","Hiragana + Katakana","Hiragana + Katakana","هيراغانا + كاتاكانا","平假名 + 片假名","Хирагана + Катакана","Hiragana + Katakana","Hiragana + Katakana","Hiragana + Katakana"],"spell-latin":["ひらがな＋カタカナ＋英字","Hiragana + Katakana + Latin letters","Hiragana + Katakana + lettres latines","Hiragana + Katakana + letras latinas","Hiragana + Katakana + letras latinas","هيراغانا + كاتاكانا + حروف لاتينية","平假名 + 片假名 + 拉丁字母","Хирагана + Катакана + латиница","Hiragana + Katakana + huruf Latin","Hiragana + Katakana + lateinische Buchstaben","Hiragana + Katakana + herufi za Kilatini"],"spell-all":["all（＋漢字）","All (+ Kanji)","Tout (+ Kanji)","Todo (+ Kanji)","Tudo (+ Kanji)","الكل (+ كانجي)","全部（加汉字）","Все (+ Кандзи)","Semua (+ Kanji)","Alle (+ Kanji)","Zote (+ Kanji)"],"spell-decimal-v2":["数字（v2・検査付き）","Digits (v2, checked)","Chiffres (v2, contrôle)","Dígitos (v2, con comprobación)","Dígitos (v2, com verificação)","أرقام (v2، مع تحقق)","数字（v2，带校验）","Цифры (v2, с проверкой)","Digit (v2, dengan pemeriksaan)","Ziffern (v2, mit Prüfung)","Tarakimu (v2, zenye ukaguzi)"],"spell-kinds":["呪文の文字","Spell characters","Caractères de la formule","Caracteres del hechizo","Caracteres do feitiço","حروف التعويذة","咒语的字符","Символы заклинания","Huruf mantra","Zeichen der Formel","Herufi za uchawi"],"spell-wrong":["じゅもんが ちがいます","That spell is not right","Cette formule n'est pas la bonne","Ese hechizo no es correcto","Esse feitiço não está certo","هذه التعويذة غير صحيحة","咒语不对","Заклинание неверное","Mantra itu salah","Die Formel stimmt nicht","Uchawi huo si sahihi"],"spell-failed":["復元できませんでした。元のデータは残っています","Restore failed. Original data was kept","Restauration impossible. Les données d’origine sont conservées","No se pudo restaurar. Se conservaron los datos originales","Não foi possível restaurar. Os dados originais foram mantidos","تعذرت الاستعادة. تم الاحتفاظ بالبيانات الأصلية","恢复失败。原有数据已保留","Не удалось восстановить. Исходные данные сохранены","Pemulihan gagal. Data asli tetap tersimpan","Wiederherstellung fehlgeschlagen. Die ursprünglichen Daten blieben erhalten","Urejeshaji umeshindwa. Data ya awali imehifadhiwa"],"spell-partial":["一部の値を元に戻せませんでした","Some values could not be rolled back","Certaines valeurs n’ont pas pu être rétablies","No se pudieron revertir algunos valores","Alguns valores não puderam ser revertidos","تعذّر التراجع عن بعض القيم","部分值无法回滚","Не удалось откатить некоторые значения","Beberapa nilai tidak dapat dikembalikan","Einige Werte konnten nicht zurückgesetzt werden","Baadhi ya thamani hazikuweza kurejeshwa"],"spell-qr":["QRコードで見せる","Show as a QR code","Afficher en QR code","Mostrar como código QR","Mostrar como QR code","عرض كرمز QR","显示为二维码","Показать QR-код","Tampilkan sebagai kode QR","Als QR-Code zeigen","Onyesha kama msimbo wa QR"],"spell-camera":["カメラでQRコードを読む","Read a QR code with the camera","Lire un QR code avec la caméra","Leer un código QR con la cámara","Ler um QR code com a câmera","قراءة رمز QR بالكاميرا","用相机读取二维码","Считать QR-код камерой","Baca kode QR dengan kamera","QR-Code mit der Kamera lesen","Soma msimbo wa QR kwa kamera"],"spell-file":["写真か保存したファイルから読む","Read from a photo or a saved file","Lire depuis une photo ou un fichier enregistré","Leer desde una foto o un archivo guardado","Ler de uma foto ou arquivo salvo","القراءة من صورة أو ملف محفوظ","从照片或保存的文件读取","Считать с фото или из сохранённого файла","Baca dari foto atau berkas tersimpan","Aus Foto oder gespeicherter Datei lesen","Soma kutoka picha au faili iliyohifadhiwa"],"spell-keep":["ファイルに保存","Save as a file","Enregistrer dans un fichier","Guardar como archivo","Salvar como arquivo","الحفظ كملف","保存为文件","Сохранить в файл","Simpan sebagai berkas","Als Datei speichern","Hifadhi kama faili"],"spell-ready":["押すと今の内容と入れ替わります","Press to replace what is here now","Appuyez pour remplacer le contenu actuel","Pulsa para reemplazar lo que hay ahora","Toque para substituir o que há agora","اضغط لاستبدال المحتوى الحالي","按下后将替换当前内容","Нажмите, чтобы заменить текущие данные","Tekan untuk mengganti isi saat ini","Drücken, um den jetzigen Inhalt zu ersetzen","Bonyeza kubadilisha yaliyopo sasa"],"spell-inside":["保存した中身が入っています","This code holds your saved data","Ce code contient vos données enregistrées","Este código contiene tus datos guardados","Este código contém seus dados salvos","يحتوي هذا الرمز على بياناتك المحفوظة","此二维码包含你保存的内容","В этом коде ваши сохранённые данные","Kode ini memuat data tersimpan Anda","Dieser Code enthält deine gespeicherten Daten","Msimbo huu una data yako iliyohifadhiwa"],"spell-over":["1枚に入りません","Too large for one code","Trop grand pour un seul code","Demasiado grande para un código","Grande demais para um código","أكبر من أن يسعه رمز واحد","一张二维码放不下","Не помещается в один код","Terlalu besar untuk satu kode","Zu groß für einen Code","Kubwa mno kwa msimbo mmoja"],"spell-none":["QRコードが見つかりません","No QR code found","Aucun QR code trouvé","No se encontró ningún código QR","Nenhum QR code encontrado","لم يُعثر على رمز QR","未找到二维码","QR-код не найден","Kode QR tidak ditemukan","Kein QR-Code gefunden","Hakuna msimbo wa QR uliopatikana"],"spell-camera-off":["カメラを使えません。🖼️ で写真から読めます","The camera is not available. 🖼️ reads a photo","La caméra n’est pas disponible. 🖼️ lit une photo","La cámara no está disponible. 🖼️ lee una foto","A câmera não está disponível. 🖼️ lê uma foto","الكاميرا غير متاحة. 🖼️ يقرأ صورة","无法使用相机。可用 🖼️ 读取照片","Камера недоступна. 🖼️ читает фото","Kamera tidak tersedia. 🖼️ membaca foto","Die Kamera ist nicht verfügbar. 🖼️ liest ein Foto","Kamera haipatikani. 🖼️ husoma picha"],"spell-off":["読み込めませんでした。もう一度押してください","It did not load. Press again","Le chargement a échoué. Réessayez","No se pudo cargar. Pulsa otra vez","Não carregou. Toque novamente","تعذّر التحميل. اضغط مرة أخرى","加载失败，请再按一次","Не загрузилось. Нажмите ещё раз","Gagal dimuat. Tekan lagi","Nicht geladen. Bitte noch einmal drücken","Haikupakia. Bonyeza tena"],"spell-without":["大きいので呪文には入りません","Too large for a spell","Trop volumineux pour une formule","Demasiado grande para un hechizo","Grande demais para um feitiço","أكبر من أن تحمله تعويذة","太大，无法放入咒语","Слишком велико для заклинания","Terlalu besar untuk mantra","Zu groß für eine Formel","Kubwa mno kwa uchawi"],"doors":["出典・参考リンク","Sources and references","Sources et références","Fuentes y referencias","Fontes e referências","المصادر والمراجع","出处与参考","Источники и ссылки","Sumber dan rujukan","Quellen und Verweise","Vyanzo na marejeo"],"share":["共有","Share","Partager","Compartir","Compartilhar","مشاركة","分享","Поделиться","Bagikan","Teilen","Shiriki"],"share-quote":["引用文をコピー","Copy quote","Copier la citation","Copiar cita","Copiar citação","نسخ الاقتباس","复制引用","Копировать цитату","Salin kutipan","Zitat kopieren","Nakili nukuu"],"clip":["クリップボード","Clipboard","Presse-papiers","Portapapeles","Área de transferência","الحافظة","剪贴板","Буфер обмена","Papan klip","Zwischenablage","Ubao wa kunakili"],"pin":["このページをピン留め","Pin this page","Épingler cette page","Fijar esta página","Fixar esta página","تثبيت هذه الصفحة","固定此页","Закрепить эту страницу","Sematkan halaman ini","Diese Seite anheften","Bandika ukurasa huu"],"print":["印刷","Print","Imprimer","Imprimir","Imprimir","طباعة","打印","Печать","Cetak","Drucken","Chapisha"],"fullscreen":["全画面","Full screen","Plein écran","Pantalla completa","Tela cheia","ملء الشاشة","全屏","Во весь экран","Layar penuh","Vollbild","Skrini nzima"],"share-native":["端末の共有メニュー","Share from this device","Partager depuis cet appareil","Compartir desde este dispositivo","Compartilhar deste dispositivo","المشاركة من هذا الجهاز","用本设备分享","Поделиться с устройства","Bagikan dari perangkat ini","Von diesem Gerät teilen","Shiriki kutoka kifaa hiki"],"share-link":["アドレスをコピー","Copy the address","Copier l'adresse","Copiar la dirección","Copiar o endereço","نسخ العنوان","复制地址","Копировать адрес","Salin alamat","Adresse kopieren","Nakili anwani"],"share-x":["X で共有","Share on X","Partager sur X","Compartir en X","Compartilhar no X","مشاركة على X","分享到 X","Поделиться в X","Bagikan di X","Auf X teilen","Shiriki kwenye X"],"read-back":["前の文","Previous text","Texte précédent","Texto anterior","Texto anterior","النص السابق","上一段","Предыдущий текст","Teks sebelumnya","Vorheriger Text","Maandishi yaliyotangulia"],"read-play":["再生・一時停止","Play or pause","Lecture ou pause","Reproducir o pausar","Reproduzir ou pausar","تشغيل أو إيقاف مؤقت","播放或暂停","Воспроизвести или пауза","Putar atau jeda","Abspielen oder anhalten","Cheza au sitisha"],"read-next":["次の文","Next text","Texte suivant","Texto siguiente","Próximo texto","النص التالي","下一段","Следующий текст","Teks berikutnya","Nächster Text","Maandishi yanayofuata"],"read-stop":["読み上げを止める","Stop reading","Arrêter la lecture","Detener la lectura","Parar a leitura","إيقاف القراءة","停止朗读","Остановить чтение","Hentikan pembacaan","Vorlesen beenden","Acha kusoma"],"read-fail":["声を出せませんでした","The voice could not be played","Impossible de lire la voix","No se pudo reproducir la voz","Não foi possível reproduzir a voz","تعذر تشغيل الصوت","无法播放语音","Не удалось воспроизвести голос","Suara tidak dapat diputar","Die Stimme konnte nicht abgespielt werden","Sauti haikuweza kuchezwa"],"read-none":["読める文がありません","Nothing here can be read aloud","Rien à lire à voix haute ici","No hay nada que leer en voz alta","Não há nada para ler em voz alta","لا يوجد ما يمكن قراءته","没有可朗读的内容","Здесь нечего прочитать вслух","Tidak ada yang bisa dibacakan","Hier gibt es nichts vorzulesen","Hakuna cha kusoma kwa sauti"],"read-here":["見えている所から読む","Read from what is on screen","Lire à partir de l’écran","Leer desde lo que se ve","Ler a partir do que está na tela","اقرأ من الظاهر على الشاشة","从屏幕所见处朗读","Читать с видимого места","Baca dari yang terlihat","Ab dem Sichtbaren vorlesen","Soma kuanzia kinachoonekana"],"read-voice":["読み上げボイス","Read-aloud voice","Voix de lecture","Voz de lectura","Voz de leitura","صوت القراءة","朗读语音","Голос чтения","Suara bacaan","Vorlesestimme","Sauti ya kusoma"],"read-voice-auto":["自動（既定）","Automatic (default)","Automatique (par défaut)","Automática (predeterminada)","Automática (padrão)","تلقائي (افتراضي)","自动（默认）","Автоматически (по умолчанию)","Otomatis (bawaan)","Automatisch (Standard)","Otomatiki (chaguo-msingi)"],"read-voice-none":["端末内の追加ボイスはありません。","No additional on-device voices.","Aucune voix locale supplémentaire.","No hay voces locales adicionales.","Não há vozes locais adicionais.","لا توجد أصوات محلية إضافية.","没有其他设备端语音。","Нет дополнительных локальных голосов.","Tidak ada suara lokal tambahan.","Keine zusätzlichen lokalen Stimmen.","Hakuna sauti nyingine kwenye kifaa."],"read-voice-missing":["保存した声は利用できません。自動で読みます。","Saved voice unavailable; using automatic selection.","Voix enregistrée indisponible ; choix automatique.","Voz guardada no disponible; selección automática.","Voz salva indisponível; seleção automática.","الصوت المحفوظ غير متاح؛ اختيار تلقائي.","保存的语音不可用；自动选择。","Сохранённый голос недоступен; автовыбор.","Suara tersimpan tidak tersedia; pilihan otomatis.","Gespeicherte Stimme nicht verfügbar; automatische Auswahl.","Sauti iliyohifadhiwa haipatikani; chaguo la otomatiki."],"read-voice-note":["端末内だけ。言語に合わない声は自動へ。次の文から反映。","On-device only. Automatic for another language; applies from the next sentence.","Sur l’appareil uniquement. Automatique pour une autre langue ; dès la phrase suivante.","Solo en el dispositivo. Automática para otro idioma; desde la frase siguiente.","Só no dispositivo. Automática para outro idioma; a partir da próxima frase.","على الجهاز فقط. اختيار تلقائي للغة أخرى؛ من الجملة التالية.","仅在设备上运行。其他语言自动选择；下一句生效。","Только на устройстве. Для другого языка — автовыбор; со следующего предложения.","Hanya di perangkat. Otomatis untuk bahasa lain; mulai kalimat berikutnya.","Nur auf dem Gerät. Automatisch bei anderer Sprache; ab dem nächsten Satz.","Kwenye kifaa tu. Otomatiki kwa lugha nyingine; kuanzia sentensi inayofuata."],"font-ui":["表示の書体","Display font","Police d’affichage","Fuente de pantalla","Fonte de exibição","خط العرض","显示字体","Шрифт интерфейса","Font tampilan","Anzeigeschrift","Fonti ya onyesho"],"font-default":["標準（メイリオ）","Default (Meiryo)","Par défaut (Meiryo)","Predeterminada (Meiryo)","Padrão (Meiryo)","الافتراضي (Meiryo)","默认（Meiryo）","По умолчанию (Meiryo)","Bawaan (Meiryo)","Standard (Meiryo)","Chaguo-msingi (Meiryo)"],"font-gothic":["ゴシック（端末のサンセリフ）","Gothic (device sans-serif)","Gothique (sans-serif local)","Gótica (sans-serif local)","Gótica (sans-serif local)","قوطي (بلا زوائد من الجهاز)","黑体（设备无衬线）","Готический (системный без засечек)","Gothic (sans-serif perangkat)","Gotisch (lokale Sans-Serif)","Gothic (sans-serif ya kifaa)"],"font-mincho":["明朝（端末のセリフ）","Mincho (device serif)","Mincho (serif local)","Mincho (serif local)","Mincho (serif local)","مينشو (بزوائد من الجهاز)","明朝（设备衬线）","Минчо (системный с засечками)","Mincho (serif perangkat)","Mincho (lokale Serif)","Mincho (serif ya kifaa)"],"table-spacing":["表の余白","Table spacing","Espacement des tableaux","Espaciado de tablas","Espaçamento de tabelas","تباعد الجداول","表格间距","Отступы таблиц","Jarak tabel","Tabellenabstand","Nafasi ya jedwali"],"table-spacing-narrow":["狭い","Narrow","Étroit","Estrecho","Estreito","ضيق","窄","Узкий","Sempit","Eng","Nyembamba"],"table-spacing-normal":["普通","Normal","Normal","Normal","Normal","عادي","普通","Обычный","Normal","Normal","Kawaida"],"table-spacing-wide":["広い","Wide","Large","Amplio","Amplo","واسع","宽","Широкий","Lebar","Weit","Pana"],"history-undo":["1つ戻す","Undo one","Annuler une action","Deshacer una acción","Desfazer uma ação","تراجع خطوة واحدة","撤销一步","Отменить один шаг","Urungkan satu langkah","Einen Schritt zurück","Tendua hatua moja"],"history-undo-2":["2つ戻す","Undo two","Annuler deux actions","Deshacer dos acciones","Desfazer duas ações","تراجع خطوتين","撤销两步","Отменить два шага","Urungkan dua langkah","Zwei Schritte zurück","Tendua hatua mbili"],"history-redo":["1つ進める","Redo one","Rétablir une action","Rehacer una acción","Refazer uma ação","إعادة خطوة واحدة","重做一步","Повторить один шаг","Ulangi satu langkah","Einen Schritt vor","Rudia hatua moja"],"history-redo-2":["2つ進める","Redo two","Rétablir deux actions","Rehacer dos acciones","Refazer duas ações","إعادة خطوتين","重做两步","Повторить два шага","Ulangi dua langkah","Zwei Schritte vor","Rudia hatua mbili"],"history-hold":["今の状態を一時保持","Hold current state temporarily","Garder temporairement cet état","Mantener temporalmente este estado","Manter temporariamente este estado","حفظ الحالة مؤقتًا","暂存当前状态","Временно сохранить состояние","Simpan keadaan sementara","Aktuellen Zustand vorübergehend halten","Hifadhi hali kwa muda"],"history-restore":["一時保持した状態に戻す","Restore held state","Rétablir l’état gardé","Restaurar el estado guardado","Restaurar estado temporário","استعادة الحالة المحفوظة","恢复暂存状态","Восстановить сохранённое состояние","Pulihkan keadaan sementara","Gehaltenen Zustand wiederherstellen","Rejesha hali iliyohifadhiwa"],"float-controls":["操作を浮かせる","Float controls","Afficher les commandes flottantes","Mantener controles flotantes","Fixar controles flutuantes","إظهار عناصر التحكم العائمة","浮动操作按钮","Закрепить плавающие элементы управления","Apungkan kontrol","Steuerelemente schwebend anzeigen","Elekeza vidhibiti juu"],"history-unsupported":["この工房では履歴操作を使えません","History actions are not available in this studio","Les actions d’historique ne sont pas disponibles dans cet atelier","Las acciones de historial no están disponibles en este taller","As ações de histórico não estão disponíveis neste estúdio","إجراءات السجل غير متاحة في هذا الاستوديو","此工作室不支持历史操作","Действия с историей недоступны в этой студии","Tindakan riwayat tidak tersedia di studio ini","Verlaufsaktionen sind in diesem Studio nicht verfügbar","Vitendo vya historia havipatikani katika studio hii"],"history-empty":["戻せる・進める履歴がありません","No history to undo or redo","Aucun historique à annuler ou rétablir","No hay historial para deshacer o rehacer","Sem histórico para desfazer ou refazer","لا يوجد سجل للتراجع أو الإعادة","没有可撤销或重做的历史","Нет истории для отмены или повтора","Tidak ada riwayat untuk dibatalkan atau diulang","Kein Verlauf zum Rückgängig- oder Wiederholen","Hakuna historia ya kutendua au kurudia"],"expect":["期待される出力","Expected output","Sortie attendue","Salida esperada","Saída esperada","المخرجات المتوقعة","预期输出","Ожидаемый вывод","Keluaran yang diharapkan","Erwartete Ausgabe","Matokeo yanayotarajiwa"],"needs":["前提条件","Prerequisites","Prérequis","Requisitos previos","Pré-requisitos","المتطلبات المسبقة","先决条件","Предварительные условия","Prasyarat","Voraussetzungen","Mahitaji ya awali"],"trouble":["失敗時の確認","If it fails","En cas d'échec","Si falla","Se falhar","عند الفشل","失败时检查","Если не получилось","Jika gagal","Wenn es fehlschlägt","Ikishindikana"],"seen":["失敗例","Failure example","Exemple d'échec","Ejemplo de fallo","Exemplo de falha","مثال على الفشل","失败示例","Пример сбоя","Contoh kegagalan","Fehlerbeispiel","Mfano wa kushindwa"],"check":["確認ポイント","What to check","Points à vérifier","Qué revisar","O que verificar","ما يجب التحقق منه","检查要点","Что проверить","Yang perlu diperiksa","Was zu prüfen ist","Cha kukagua"],"fix":["対処","Fix","Solution","Solución","Solução","الحل","处理方法","Решение","Solusi","Abhilfe","Suluhisho"],"record":["再現記録","Your record","Votre relevé","Tu registro","Seu registro","سجلك","复现记录","Ваша запись","Catatan Anda","Ihr Protokoll","Rekodi yako"],"status":["状態","Status","Statut","Estado","Estado","الحالة","状态","Статус","Keadaan","Zustand","Hali"],"date":["検証日","Date checked","Date de vérification","Fecha de verificación","Data da verificação","تاريخ التحقق","验证日期","Дата проверки","Tanggal pemeriksaan","Prüfdatum","Tarehe ya ukaguzi"],"actual":["実際の出力・終了コード","Actual output and exit code","Sortie réelle et code de sortie","Salida real y código de salida","Saída real e código de saída","المخرجات الفعلية ورمز الخروج","实际输出与退出码","Фактический вывод и код выхода","Keluaran aktual dan kode keluar","Tatsächliche Ausgabe und Exit-Code","Matokeo halisi na msimbo wa kutoka"],"note":["環境・バージョン・備考","Environment, version, notes","Environnement, version, notes","Entorno, versión, notas","Ambiente, versão, notas","البيئة والإصدار والملاحظات","环境、版本、备注","Окружение, версия, заметки","Lingkungan, versi, catatan","Umgebung, Version, Notizen","Mazingira, toleo, maelezo"],"copy":["コピー","Copy","Copier","Copiar","Copiar","نسخ","复制","Копировать","Salin","Kopieren","Nakili"],"copied":["コピー済み","Copied","Copié","Copiado","Copiado","تم النسخ","已复制","Скопировано","Tersalin","Kopiert","Imenakiliwa"],"copy_failed":["コピーできませんでした","Could not copy","Copie impossible","No se pudo copiar","Não foi possível copiar","تعذر النسخ","无法复制","Не удалось скопировать","Gagal menyalin","Kopieren fehlgeschlagen","Imeshindwa kunakili"],"search":["検索","Search","Rechercher","Buscar","Pesquisar","بحث","搜索","Поиск","Cari","Suchen","Tafuta"],"all":["すべて","All","Tous","Todos","Todos","الكل","全部","Все","Semua","Alle","Zote"],"export":["記録を JSON で保存","Save records as JSON","Enregistrer en JSON","Guardar registros en JSON","Salvar registros em JSON","حفظ السجلات بصيغة JSON","将记录保存为 JSON","Сохранить записи в JSON","Simpan catatan sebagai JSON","Protokolle als JSON speichern","Hifadhi rekodi kama JSON"],"import":["記録を読み込む","Load records","Charger des relevés","Cargar registros","Carregar registros","تحميل السجلات","载入记录","Загрузить записи","Muat catatan","Protokolle laden","Pakia rekodi"],"loaded":["記録を読み込みました。","Records loaded.","Relevés chargés.","Registros cargados.","Registros carregados.","تم تحميل السجلات.","已载入记录。","Записи загружены.","Catatan dimuat.","Protokolle geladen.","Rekodi zimepakiwa."],"stale":["別の版の記録を読み込み、状態を戻しました。","Loaded records of another version; their states were reset.","Relevés d'une autre version chargés ; états réinitialisés.","Registros de otra versión cargados; estados restablecidos.","Registros de outra versão carregados; estados redefinidos.","تم تحميل سجلات من إصدار آخر وإعادة تعيين حالاتها.","已载入其他版本的记录，状态已重置。","Загружены записи другой версии; статусы сброшены.","Catatan versi lain dimuat; statusnya diatur ulang.","Protokolle einer anderen Version geladen; Status zurückgesetzt.","Rekodi za toleo jingine zimepakiwa; hali zimerejeshwa."],"bad":["記録を読み込めません。このページから保存した JSON を選んでください。","Cannot read these records. Choose a JSON saved from this page.","Impossible de lire ces relevés. Choisissez un JSON enregistré depuis cette page.","No se pueden leer los registros. Elige un JSON guardado desde esta página.","Não foi possível ler os registros. Escolha um JSON salvo nesta página.","تعذرت قراءة السجلات. اختر ملف JSON محفوظًا من هذه الصفحة.","无法读取记录。请选择从本页保存的 JSON。","Не удалось прочитать записи. Выберите JSON, сохранённый с этой страницы.","Catatan tidak dapat dibaca. Pilih JSON yang disimpan dari halaman ini.","Protokolle nicht lesbar. Wählen Sie ein von dieser Seite gespeichertes JSON.","Rekodi hazisomeki. Chagua JSON iliyohifadhiwa kutoka ukurasa huu."],"empty":["該当する手順はありません。","No matching steps.","Aucune étape correspondante.","No hay pasos que coincidan.","Nenhuma etapa correspondente.","لا توجد خطوات مطابقة.","没有符合的步骤。","Подходящих шагов нет.","Tidak ada langkah yang cocok.","Keine passenden Schritte.","Hakuna hatua zinazolingana."],"choice":["実行方法","How to run","Comment exécuter","Cómo ejecutar","Como executar","طريقة التشغيل","运行方式","Способ запуска","Cara menjalankan","Ausführungsart","Jinsi ya kuendesha"],"env":["環境","Environment","Environnement","Entorno","Ambiente","البيئة","环境","Окружение","Lingkungan","Umgebung","Mazingira"],"run":["🤖 CI で実行する手順","🤖 Run in CI","🤖 Exécuté par la CI","🤖 Se ejecuta en CI","🤖 Executado na CI","🤖 يُشغَّل في CI","🤖 由 CI 运行","🤖 Выполняется в CI","🤖 Dijalankan di CI","🤖 Läuft in der CI","🤖 Huendeshwa kwenye CI"],"ran":["🤖 CI で実行した結果","🤖 What CI ran","🤖 Résultat de la CI","🤖 Resultado en CI","🤖 Resultado na CI","🤖 نتيجة التشغيل في CI","🤖 CI 运行结果","🤖 Результат в CI","🤖 Hasil di CI","🤖 Ergebnis der CI","🤖 Matokeo ya CI"],"state-todo":["調査中","Investigating","En examen","Investigando","Investigando","قيد الفحص","调查中","Изучается","Diselidiki","In Prüfung","Inachunguzwa"],"state-doing":["着手中","In progress","En cours","En curso","Em andamento","قيد التنفيذ","进行中","В работе","Dikerjakan","In Arbeit","Inaendelea"],"state-pass":["完了","Done","Terminé","Hecho","Concluído","مكتمل","完成","Готово","Selesai","Erledigt","Imekamilika"],"state-hold":["保留","On hold","En attente","En espera","Em espera","معلّق","搁置","Отложено","Ditunda","Zurückgestellt","Imesitishwa"],"state-block":["ブロッカー","Blocker","Bloquant","Bloqueante","Bloqueio","عائق","阻塞","Блокер","Penghambat","Blockade","Kizuizi"],"filter-box":["絞り込み","Filter","Filtrer","Filtrar","Filtrar","تصفية","筛选","Фильтр","Saring","Filtern","Chuja"],"save-json":["JSON を保存 ↓","Save JSON ↓","Enregistrer le JSON ↓","Guardar JSON ↓","Salvar JSON ↓","حفظ JSON ↓","保存 JSON ↓","Сохранить JSON ↓","Simpan JSON ↓","JSON speichern ↓","Hifadhi JSON ↓"],"feat-commands":["⌨️ {0} · 全 {1} コマンド","⌨️ {0} · {1} commands","⌨️ {0} · {1} commandes","⌨️ {0} · {1} comandos","⌨️ {0} · {1} comandos","⌨️ {0} · {1} أوامر","⌨️ {0} · 共 {1} 个命令","⌨️ {0} · команд: {1}","⌨️ {0} · {1} perintah","⌨️ {0} · {1} Befehle","⌨️ {0} · amri {1}"],"feat-options":["⌨️ {0} · 全 {1} オプション","⌨️ {0} · {1} options","⌨️ {0} · {1} options","⌨️ {0} · {1} opciones","⌨️ {0} · {1} opções","⌨️ {0} · {1} خيارات","⌨️ {0} · 共 {1} 个选项","⌨️ {0} · параметров: {1}","⌨️ {0} · {1} opsi","⌨️ {0} · {1} Optionen","⌨️ {0} · chaguo {1}"],"feat-none":["⌨️ {0} · 引数なし","⌨️ {0} · no arguments","⌨️ {0} · aucun argument","⌨️ {0} · sin argumentos","⌨️ {0} · sem argumentos","⌨️ {0} · بلا وسائط","⌨️ {0} · 无参数","⌨️ {0} · без аргументов","⌨️ {0} · tanpa argumen","⌨️ {0} · keine Argumente","⌨️ {0} · hakuna hoja"],"feat-public":["🐍 {0} · 全 {1} 個（_ 以外の公開名）","🐍 {0} · {1} public names (not _)","🐍 {0} · {1} noms publics (hors _)","🐍 {0} · {1} nombres públicos (sin _)","🐍 {0} · {1} nomes públicos (sem _)","🐍 {0} · {1} أسماء عامة (بلا _)","🐍 {0} · 共 {1} 个公开名称（非 _）","🐍 {0} · публичных имён: {1} (без _)","🐍 {0} · {1} nama publik (tanpa _)","🐍 {0} · {1} öffentliche Namen (ohne _)","🐍 {0} · majina ya umma {1} (bila _)"],"feat-all":["🐍 {0} · 全 {1} 個（__all__）","🐍 {0} · {1} names (__all__)","🐍 {0} · {1} noms (__all__)","🐍 {0} · {1} nombres (__all__)","🐍 {0} · {1} nomes (__all__)","🐍 {0} · {1} أسماء (__all__)","🐍 {0} · 共 {1} 个（__all__）","🐍 {0} · имён: {1} (__all__)","🐍 {0} · {1} nama (__all__)","🐍 {0} · {1} Namen (__all__)","🐍 {0} · majina {1} (__all__)"],"feat-shared":["（共通）","(shared)","(commun)","(común)","(comum)","(مشترك)","（通用）","(общее)","(umum)","(gemeinsam)","(ya pamoja)"],"feat-command":["⌨️ コマンド","⌨️ Command","⌨️ Commande","⌨️ Comando","⌨️ Comando","⌨️ الأمر","⌨️ 命令","⌨️ Команда","⌨️ Perintah","⌨️ Befehl","⌨️ Amri"],"feat-about-options":["📝 説明 · ⚙️ オプション","📝 Description · ⚙️ Options","📝 Description · ⚙️ Options","📝 Descripción · ⚙️ Opciones","📝 Descrição · ⚙️ Opções","📝 الوصف · ⚙️ الخيارات","📝 说明 · ⚙️ 选项","📝 Описание · ⚙️ Параметры","📝 Deskripsi · ⚙️ Opsi","📝 Beschreibung · ⚙️ Optionen","📝 Maelezo · ⚙️ Chaguo"],"feat-option":["⚙️ オプション","⚙️ Option","⚙️ Option","⚙️ Opción","⚙️ Opção","⚙️ الخيار","⚙️ 选项","⚙️ Параметр","⚙️ Opsi","⚙️ Option","⚙️ Chaguo"],"feat-about":["📝 説明","📝 Description","📝 Description","📝 Descripción","📝 Descrição","📝 الوصف","📝 说明","📝 Описание","📝 Deskripsi","📝 Beschreibung","📝 Maelezo"],"feat-name":["🐍 名前（🔧 関数 · 🧱 クラス · 📦 値 · ↪️ 取り込み）","🐍 Name (🔧 function · 🧱 class · 📦 value · ↪️ import)","🐍 Nom (🔧 fonction · 🧱 classe · 📦 valeur · ↪️ import)","🐍 Nombre (🔧 función · 🧱 clase · 📦 valor · ↪️ importación)","🐍 Nome (🔧 função · 🧱 classe · 📦 valor · ↪️ importação)","🐍 الاسم (🔧 دالة · 🧱 صنف · 📦 قيمة · ↪️ استيراد)","🐍 名称（🔧 函数 · 🧱 类 · 📦 值 · ↪️ 导入）","🐍 Имя (🔧 функция · 🧱 класс · 📦 значение · ↪️ импорт)","🐍 Nama (🔧 fungsi · 🧱 kelas · 📦 nilai · ↪️ impor)","🐍 Name (🔧 Funktion · 🧱 Klasse · 📦 Wert · ↪️ Import)","🐍 Jina (🔧 kitendaji · 🧱 darasa · 📦 thamani · ↪️ kuingiza)"],"guide-features":["🧩 機能一覧","🧩 Features","🧩 Fonctionnalités","🧩 Funciones","🧩 Recursos","🧩 الميزات","🧩 功能一览","🧩 Возможности","🧩 Fitur","🧩 Funktionen","🧩 Vipengele"],"guide-verify":["🔬 検証ガイド","🔬 Verification guide","🔬 Guide de vérification","🔬 Guía de verificación","🔬 Guia de verificação","🔬 دليل التحقق","🔬 验证指南","🔬 Руководство по проверке","🔬 Panduan verifikasi","🔬 Prüfanleitung","🔬 Mwongozo wa uthibitishaji"],"guide-results":["🔬 検証結果","🔬 Verification results","🔬 Résultats de vérification","🔬 Resultados de verificación","🔬 Resultados da verificação","🔬 نتائج التحقق","🔬 验证结果","🔬 Результаты проверки","🔬 Hasil verifikasi","🔬 Prüfergebnisse","🔬 Matokeo ya uthibitishaji"],"guide-reproduce":["手元で再現する","Reproduce locally","Reproduire en local","Reproducir localmente","Reproduzir localmente","إعادة التنفيذ محليًا","在本地复现","Повторить локально","Ulangi secara lokal","Lokal nachvollziehen","Rudia kwenye kifaa chako"],"result-pass":["成功","Passed","Réussite","Correcto","Sucesso","نجح","成功","Успешно","Berhasil","Erfolgreich","Imefaulu"],"result-fail":["失敗","Failed","Échec","Error","Falha","فشل","失败","Ошибка","Gagal","Fehlgeschlagen","Imeshindwa"],"result-missing":["結果なし","No result","Aucun résultat","Sin resultado","Sem resultado","لا توجد نتيجة","无结果","Нет результата","Tanpa hasil","Kein Ergebnis","Hakuna matokeo"],"result-manual":["手動の手順","Manual steps","Étapes manuelles","Pasos manuales","Etapas manuais","خطوات يدوية","手动步骤","Ручные шаги","Langkah manual","Manuelle Schritte","Hatua za mkono"],"result-match":["指定文字列あり","Expected text found in stdout","Texte attendu trouvé dans stdout","Texto esperado en stdout","Texto esperado em stdout","النص المتوقع موجود في stdout","标准输出包含预期文本","Ожидаемый текст найден в stdout","Teks yang diharapkan ada di stdout","Erwarteter Text in stdout gefunden","Maandishi yaliyotarajiwa yapo katika stdout"],"result-mismatch":["指定文字列なし","Expected text missing from stdout","Texte attendu absent de stdout","Falta el texto esperado en stdout","Texto esperado ausente em stdout","النص المتوقع غير موجود في stdout","标准输出缺少预期文本","В stdout нет ожидаемого текста","Teks yang diharapkan tidak ada di stdout","Erwarteter Text fehlt in stdout","Maandishi yaliyotarajiwa hayapo katika stdout"],"result-empty":["出力なし","No output","Aucune sortie","Sin salida","Sem saída","لا توجد مخرجات","无输出","Нет вывода","Tanpa keluaran","Keine Ausgabe","Hakuna matokeo yaliyoandikwa"],"guide-gif":["🎞 GIF デモ","🎞 GIF demo","🎞 Démo GIF","🎞 Demo en GIF","🎞 Demonstração em GIF","🎞 عرض GIF","🎞 GIF 演示","🎞 GIF-демо","🎞 Demo GIF","🎞 GIF-Demo","🎞 Onyesho la GIF"],"guide-links":["🔗 リンク","🔗 Links","🔗 Liens","🔗 Enlaces","🔗 Ligações","🔗 روابط","🔗 链接","🔗 Ссылки","🔗 Tautan","🔗 Verweise","🔗 Viungo"],"guide-get":["📥 取得","📥 Get it","📥 Obtenir","📥 Obtener","📥 Obter","📥 الحصول عليه","📥 获取","📥 Получить","📥 Dapatkan","📥 Holen","📥 Pata"],"guide-run":["▶️ 実行","▶️ Run","▶️ Exécuter","▶️ Ejecutar","▶️ Executar","▶️ تشغيل","▶️ 运行","▶️ Запуск","▶️ Jalankan","▶️ Ausführen","▶️ Endesha"],"guide-python":["🐍 Python から呼ぶ","🐍 Call from Python","🐍 Appeler depuis Python","🐍 Llamar desde Python","🐍 Chamar do Python","🐍 الاستدعاء من Python","🐍 从 Python 调用","🐍 Вызов из Python","🐍 Panggil dari Python","🐍 Aus Python aufrufen","🐍 Ita kutoka Python"]};
// 🌐 One catalogue word in a language ({0} filled in; a word missing there is the English one).
export const chromeWord=(lang,key,...a)=>{const row=CHROME_TEXT[key];return(row[CHROME_LANGS.indexOf(lang)]??row[1]).replace(/\{(\d)\}/g,(_,i)=>a[i])};
// ── The shell: what a world's header and side share with 🧰 the chrome of a tool page (chrome_html) ──
export function minutesUntil(now,at){return Math.ceil(((at-now)%1440+1440)%1440)}
export function boardClock(now,offset){const seconds=((now+offset*60)%86400+86400)%86400,whole=Math.floor(seconds);return{clock:[Math.floor(whole/3600),Math.floor(whole/60)%60,whole%60].map(v=>String(v).padStart(2,"0")).join(":"),minutes:seconds/60}}
export function boardSeconds(chars,cps=8){return Math.max(8,Math.round(chars/cps*10)/10)}
export function gaugeState(now,start,end,cells){const m=n=>((n%1440)+1440)%1440,span=m(end-start)||1440,el=m(now-start);if(el<span)return[Math.floor(el*cells/span),Math.floor(el*100/span),"active"];return m(start-now)<=m(now-end)?[0,0,"before"]:[cells,100,"after"]}
export function gaugeCells(filled,cells,done,todo){return done.repeat(filled)+todo.repeat(cells-filled)}
export function clockLabel(minutes){const h=Math.floor(minutes/60)%24,m=minutes%60;return String(h).padStart(2,"0")+":"+String(m).padStart(2,"0")}
export function zoneOffset(rows,t){let lo=0,hi=rows.length/2-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(rows[2*mid]<=t)lo=mid;else hi=mid-1}return rows[2*lo+1]}
export function utcOffsetLabel(offset){if(offset===0)return"UTC";const a=Math.abs(offset),h=Math.floor(a/60),m=a%60;return"UTC"+(offset>0?"+":"-")+h+(m?":"+String(m).padStart(2,"0"):"")}
// Browser's standard clock adapter follows the same observation fields as yourself.clock_facts.
// The device is the time source on a static website, not the build or server host.
export function clockObservation(date=new Date(),fixedOffset=null){
  const ms=date.getTime();
  if(!Number.isFinite(ms))throw new RangeError("invalid clock instant");
  const offset_minutes=fixedOffset===null?(-Math.round(date.getTimezoneOffset())||0):fixedOffset;
  if(!Number.isInteger(offset_minutes)||Math.abs(offset_minutes)>840)throw new RangeError("invalid clock offset");
  const sign=offset_minutes<0?"-":"+",a=Math.abs(offset_minutes),p=n=>String(n).padStart(2,"0");
  const timezone=fixedOffset===null?(Intl.DateTimeFormat().resolvedOptions().timeZone||null):null;
  return {unix_seconds:ms/1000,observed_at_utc:date.toISOString(),
    local_time:new Date(ms+offset_minutes*60000).toISOString().slice(0,-1)+sign+p(Math.floor(a/60))+":"+p(a%60),
    timezone,offset_minutes};
}
// The info board: its clock (HH:MM:SS, once a second), "in N min", gauges and zone clocks (HH:MM). Returns {tick, clockNow}.
export function bindBoard(board){const hm=t=>{const[h,m]=t.split(":").map(Number);return h*60+m},clockNow=()=>{const sample=clockObservation(new Date(),board.dataset.offset===""?null:Number(board.dataset.offset));return{...sample,...boardClock(sample.unix_seconds,sample.offset_minutes)}},chips=[...board.querySelectorAll("[data-zone-id]")].map(z=>({id:z.dataset.zoneId,rows:JSON.parse(z.dataset.rows),out:z.querySelector("[data-zone-clock]")})),tick=()=>{const clock=clockNow(),t=clock.unix_seconds,zones=new Map(chips.map(z=>{const c=boardClock(t,zoneOffset(z.rows,t));z.out.textContent=c.clock.slice(0,5);return[z.id,c]})),at=m=>(m.dataset.zone?zones.get(m.dataset.zone):clock).minutes,c=board.querySelector("[data-clock]");c.textContent=clock.clock+(board.dataset.offsetLabel!==undefined?" "+utcOffsetLabel(clock.offset_minutes):"");for(const m of board.querySelectorAll("[data-at]")){const left=minutesUntil(at(m),hm(m.dataset.at));const lang=board.closest('[lang]')?.lang;m.textContent=left===0?chromeWord(lang,"now"):chromeWord(lang,"in",left)}for(const g of board.querySelectorAll(".ui-board-gauge")){const cells=Number(g.dataset.cells),[filled,pct]=gaugeState(Math.floor(at(g)),hm(g.dataset.from),hm(g.dataset.to),cells);g.querySelector(".ui-board-cells").textContent=gaugeCells(filled,cells,g.dataset.done,g.dataset.todo);g.querySelector(".ui-board-pct").textContent=pct+"%"}};
const run=board.querySelector(".ui-board-run");if(run)run.style.animationDuration=boardSeconds(Number(board.dataset.chars))+"s";   // also where a strict CSP drops the style attribute
// 📟 a line put in its place (a view says what it is): its pace from its own length, and it starts again at its first word (#627)
if(run&&typeof MutationObserver!=="undefined")new MutationObserver(()=>{const chars=[...run.children].filter(n=>!n.hasAttribute("aria-hidden")).reduce((n,item)=>n+item.textContent.length,0);
 board.dataset.chars=String(chars);run.style.animationDuration=boardSeconds(chars)+"s";for(const a of run.getAnimations?.()??[])a.currentTime=0}).observe(run,{childList:true});
tick();const timer=setInterval(()=>{if(board.isConnected)tick();else clearInterval(timer)},1000);return{tick,clockNow}}
// 🗒️ ⋯ ⭐ ⚙️ and the emoji of your own: shared <details name> groups provide exclusive opening; show ready menus and keep explicit dismissal.
function bindMenus(el){const menus=[...el.querySelectorAll('.ui-world-menu')];for(const m of menus)m.hidden=false;return keep=>{for(const m of menus)if(m!==keep)m.open=false}}
// A small cache in this browser, one key per world or chrome: [load, save(part)], kept by ui.js's keeper (its lines). Nothing else is written.
function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}},
  ()=>{try{return Object.keys(box()??{})}catch{return[]}}]}
const stored=slot=>{const[read,write]=keeper(slot),load=()=>{try{const v=JSON.parse(read());return v&&typeof v==='object'?v:{}}catch{return{}}};return[load,part=>write(JSON.stringify({...load(),...part}))]};
// 🌐 The words in one of eleven languages: aria-labels and tooltips (data-t names a catalogue word, data-labels carries a part's own
// words) and a text in its own languages (data-texts; dir=auto, so Arabic reads right to left in its place). ``mine`` keeps a node of
// another chrome or a world out. Then every other text and label (over several lines too) that is a catalogue word in any language,
// alone or with an emoji or an arrow around it ("🏠 ポートフォリオ", "地図へ →"), or a format by its shape (its {0} {1} kept),
// turns into this language: the words this module wrote into the page's body (a runbook, 🧩 the full list, the
// tabs every guide shares), whenever they were written. Code, a form's typing and translate=no stay as they are.
const WORD=new Map(),FORMS=[],SAID=['aria-label','title','placeholder','alt','data-ui-copied','data-ui-copy-failed','data-ui-msg-loaded','data-ui-msg-stale','data-ui-msg-bad'];
// More words join the catalogue: {key: [eleven words]}, or a site's names {ja: [the ten others]} (the chrome's data-words) under site:.
export function addWords(rows,site=false){for(const[k,r]of Object.entries(rows||{})){const key=site?'site:'+k:k,row=site?[k,...r]:r;CHROME_TEXT[key]=row;
 for(const w of row){const at=[...w.matchAll(/\{(\d)\}/g)].map(m=>+m[1]);if(at.length)FORMS.push([key,at,new RegExp('^'+w.replace(/[.*+?^$()|[\]\\]/g,'\\$&').replace(/\{\d\}/g,'(.+?)')+'$')]);else if(!WORD.has(w))WORD.set(w,key)}}}
addWords({...CHROME_TEXT});
const sayWord=(lang,text)=>{const t=text.trim();if(!t)return null;if(WORD.has(t))return text.replace(t,()=>chromeWord(lang,WORD.get(t)));
 const[,lead,core,trail]=t.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/su);if(core!==t&&WORD.has(core))return text.replace(t,()=>lead+chromeWord(lang,WORD.get(core))+trail);   // "🎞 GIF工房", "地図へ →"
 for(const[key,at,re]of FORMS){const m=t.match(re);if(m){const a=[];at.forEach((n,i)=>{a[n]=m[i+1]});return text.replace(t,()=>chromeWord(lang,key,...a))}}
 if(t.includes(' › ')){const names=t.split(' › '),said=names.map(n=>sayWord(lang,n));if(said.some(w=>w!==null))return text.replace(t,()=>said.map((w,i)=>w??names[i]).join(' › '))}   // "🌍 村 › 🌲 森": a path of names, name by name
 return null};
export const sayIn=(root,lang,mine=()=>true)=>{const pick=m=>m[lang]||m.en||m.ja;for(const n of root.querySelectorAll('[data-t],[data-labels],[data-texts]')){if(!mine(n))continue;
 if(n.dataset.t||n.dataset.labels){let w=n.dataset.labels?pick(JSON.parse(n.dataset.labels)):chromeWord(lang,n.dataset.t);if(n.dataset.labelTarget)w+=(lang==='ja'?'：':': ')+(sayWord(lang,n.dataset.labelTarget)??n.dataset.labelTarget);n.setAttribute('aria-label',w);if(n.hasAttribute('title')||n.matches('button'))n.setAttribute('title',w)}
 if(n.dataset.texts){n.textContent=pick(JSON.parse(n.dataset.texts));n.dir='auto'}}
 const keep=n=>!mine(n)||n.closest('script,style,pre,code,textarea,[contenteditable],[translate=no],[data-texts]');
 if(root.createTreeWalker||root.ownerDocument?.createTreeWalker){const doc=root.createTreeWalker?root:root.ownerDocument,walk=doc.createTreeWalker(root.body??root,4);
  for(let t;(t=walk.nextNode());){const p=t.parentElement;if(!p||keep(p))continue;const w=sayWord(lang,t.nodeValue);if(w!==null&&w!==t.nodeValue)t.nodeValue=w}}
 for(const n of root.querySelectorAll(SAID.map(a=>'['+a+']').join(','))){if(keep(n)||n.dataset.t||n.dataset.labels)continue;for(const a of SAID){const v=n.getAttribute(a);if(v===null)continue;const w=sayWord(lang,v);if(w!==null&&w!==v)n.setAttribute(a,w)}}};
// 🌐 The site's parts around a chrome or a world follow a language: the door's foot says it, a door relabels its pull-down (its
// catalogue words and "(current)" in the language), and a page of its own hears ``ui-lang`` on document ({lang, word(key, …)}).
export function sayAround(lang,mine=()=>true){for(const f of document.querySelectorAll('.ui-door-foot'))if(mine(f))f.lang=lang;
 const words=JSON.stringify(Object.fromEntries(Object.entries(CHROME_TEXT).map(([k,row])=>[row[0],chromeWord(lang,k)])));
 for(const d of document.querySelectorAll('[data-ui-door]'))if(mine(d)){d.dataset.lang=lang;d.dataset.here=chromeWord(lang,'current');d.dataset.words=words;d.dispatchEvent(new CustomEvent('ui-lang'))}
 document.dispatchEvent(new CustomEvent('ui-lang',{detail:{lang,word:(key,...a)=>chromeWord(lang,key,...a)}}))}
/* __PSWB_ROUND_FACE_MODEL__ */
// The optional home-face reads only validated appearance data, never SVG markup or personal labels.
function bindHeaderFace(el) {
 const scope=el.dataset.facePreference,svg=el.querySelector('[data-header-face]'),favicon=svg?.previousElementSibling,glyph=el.querySelector('[data-header-glyph]');
 if(!scope||!svg||!favicon)return;
 const tables=JSON.parse(svg.dataset.faceTables),key='pswb-header-face:'+scope,[read,write]=keeper(key);
 const appearance=data=>{
  const face=validateRoundFace(data,tables);
  if(Object.hasOwn(data.blocks[0],'label')||Object.hasOwn(data.blocks[0],'size'))throw Error('appearance only');
  return roundFaceShapes(face,tables);
 };
 let current=null,drawn=null,context=null;
 const display=()=>{const contextual=glyph&&context!==null;
  svg.toggleAttribute('hidden',contextual||drawn==null);favicon.toggleAttribute('hidden',contextual||drawn!=null);
  if(glyph){glyph.textContent=context??'';glyph.toggleAttribute('hidden',!contextual)}
 };
 const show=(data,shapes)=>{current=data;drawn=shapes;svg.innerHTML=shapes??'';display()};
 const load=()=>{try{const data=JSON.parse(read());show(data,data==null?null:appearance(data))}catch{show(null,null)}};
 load();
 document.addEventListener('ui-header-face',event=>{
  const detail=event.detail;
  if(detail?.scope!==scope)return;
  if(detail.data===null){write(null);show(null,null);return}
  try{const shapes=appearance(detail.data),data=JSON.parse(JSON.stringify(detail.data));write(JSON.stringify(data));show(data,shapes)}catch{}
 });
 document.addEventListener('ui-header-face-context',event=>{
  const detail=event.detail;if(detail?.scope!==scope||!glyph)return;
  const value=detail.glyph;
  if(value!==null&&(typeof value!=='string'||value.length>24||!/^(?:\p{Extended_Pictographic}|\p{Regional_Indicator}|\p{Emoji_Modifier}|\uFE0F|\u200D)+$/u.test(value)))return;
  context=value;display();
 });
 document.addEventListener('ui-header-face-read',event=>{
  if(event.detail?.scope===scope&&typeof event.detail.accept==='function')event.detail.accept(current);
 });
 document.dispatchEvent(new CustomEvent('ui-header-face-ready',{detail:{scope}}));
 globalThis.addEventListener?.('storage',event=>{if(event.key===key||event.key===null)load()});
}
// 🎨 ⚙️'s 🫧 parts: OBJECT_PART_COLORS_JS's bindObjectPartColors
function bindObjectPartColors(scope, parts, {root = document, paint, saved = {}, onChange} = {}) {
  const $ = suffix => root.querySelector(`[id="${scope}-${suffix}"]`);
  const partSel = $('part'), partColor = $('part-color');
  const partById = id => parts.find(p => p.id === id);
  const changed = Object.create(null);
  const draw = paint || ((spec, hex) => {
    for (const id of spec.targets) document.getElementById(id)?.setAttribute(spec.paint, hex || spec.default);
  });
  const put = (spec, hex) => {
    const value = typeof hex === 'string' && /^#[0-9a-f]{6}$/i.test(hex) ? hex.toLowerCase() : null;
    if (value && value !== spec.default) changed[spec.id] = value; else delete changed[spec.id];
    draw(spec, changed[spec.id] || null);
  };
  const sync = () => {
    const spec = partById(partSel.value);
    if (spec) partColor.value = changed[spec.id] || spec.default;
  };
  const tell = () => { sync(); onChange?.({...changed}); };
  const set = (id, hex) => { const spec = partById(id); if (spec) { put(spec, hex); tell(); } };
  const load = colors => { for (const spec of parts) put(spec, colors != null && Object.hasOwn(colors, spec.id) ? colors[spec.id] : null); sync(); };
  load(saved);
  partSel.addEventListener('change', sync);
  partColor.addEventListener('input', () => set(partSel.value, partColor.value));
  $('reset-part').addEventListener('click', () => set(partSel.value, null));
  $('reset-parts').addEventListener('click', () => { for (const spec of parts) put(spec, null); tell(); });
  sync();
  return {sync, set, load, changed: () => ({...changed})};
}
// 🎨 ⚙️'s colors: ui.js's bindTheme, the same lines (one choice, pswb-theme, for every page of this origin)
function bindTheme(root=document,{key="pswb-theme"}={}){const body=document.body,controls=[...root.querySelectorAll("[data-ui-theme-switch],input[name=ui-theme]")];const known=name=>controls.some(c=>c.tagName==="SELECT"?[...c.options].some(o=>o.value===name):c.value===name);if(body.dataset.uiThemePage===undefined)body.dataset.uiThemePage=body.dataset.uiTheme||"";const sync=()=>{const chosen=body.dataset.uiThemeChosen;for(const c of controls){if(c.tagName==="SELECT")c.value=chosen===undefined&&[...c.options].some(o=>o.value==="")?"":body.dataset.uiTheme;else c.checked=c.value===body.dataset.uiTheme}};const choose=name=>{if(name){body.dataset.uiThemeChosen=name;body.dataset.uiTheme=name}else{delete body.dataset.uiThemeChosen;body.dataset.uiTheme=body.dataset.uiThemePage}};const[read,write]=keeper(key),saved=read();if(saved&&known(saved))choose(saved);sync();for(const c of controls)c.addEventListener("change",()=>{if(!known(c.value))return;choose(c.value);sync();write(c.value||null)});return body.dataset.uiTheme}
async function copyText(value){const text=String(value);try{await navigator.clipboard.writeText(text)}catch(error){const box=document.createElement("textarea");box.value=text;box.setAttribute("readonly","");box.style.cssText="position:fixed;opacity:0";try{document.body.append(box);box.select();if(typeof document.execCommand!=="function"||!document.execCommand("copy"))throw error}finally{box.remove()}}document.dispatchEvent(new CustomEvent("pswb-copied",{detail:{text}}))}
function once(kind,el){
 const seen=(globalThis[Symbol.for("pysaiyanweboo.once")]??={})[kind]??=new WeakSet();
 return!seen.has(el)&&!!seen.add(el)}
// 📜 ⚙️'s spell: records.js's saveText / saveState and what they stand on, the same lines
/* __PSWB_CAMERA_SESSION__ */
/* __PSWB_FRAME_PIXELS__ */
/* __PSWB_SPELL_CODEC__ */
// 🧰 The chrome of a tool page: the board, the menus and 🌐 of a world's shell, with no map.
// 🗒️ is this page — on a screen of views, the view that shows: itself (📍), its sections (the h2 of <main>) and the rows it gave, each with a ☆. ⭐ lists the starred places of
// every page sharing the chrome's id (a place is its path and fragment on this site), so they follow you from tool to tool, as 🌐
// does. ⏯️ stops the board; ⋯ moves this screen to its top, end or nearest overflowing scroll_html region. Nothing else is kept or sent.
/** 📝 What an element shows, as Markdown: headings, paragraphs, lists, tables (GFM), quotes, code (a fence, with its language when the
 block says one), links and images by their address, native math by its text, a figure, canvas or player by its label. What is hidden,
 a script, a style, a template, a shut dialog and the site's own chrome and foot are left out; a form field gives its value. */
export function markdownBlocks(text){if(typeof text!=='string')throw new Error('markdown is text');   // 🧱 Python's markdown_blocks, block for block
 const words=t=>t.replace(/!\[([^\]]*)\]\([^)]*\)/g,'$1').replace(/\[([^\]]*)\]\(([^)]*)\)/g,'$1 ($2)').replace(/`([^`]*)`/g,'$1').replace(/(?<!\\)\*\*?/g,'').replace(/\\([\\`*_\[\]|])/g,'$1'),
  lines=text.replace(/\r\n/g,'\n').split('\n'),blocks=[];let i=0;
 while(i<lines.length){const line=lines[i],fence=/^(`{3,})([\w+-]*)$/.exec(line);
  if(fence){let end=i+1;while(end<lines.length&&lines[end]!==fence[1])end++;blocks.push({kind:'code',lang:fence[2],text:lines.slice(i+1,end).join('\n')});i=end+1;continue}
  const heading=/^(#{1,6}) (.*)$/.exec(line),item=/^( *)(- |\d+\. )(.*)$/.exec(line);
  if(!line.trim())i++;
  else if(heading){blocks.push({kind:'heading',level:heading[1].length,text:words(heading[2])});i++}
  else if(line==='---'){blocks.push({kind:'rule'});i++}
  else if(item){blocks.push({kind:'item',depth:Math.min(Math.floor(item[1].length/2),8),mark:item[2]==='- '?'•':item[2].trim().slice(0,8),text:words(item[3])});i++}
  else if(line.startsWith('| ')&&line.endsWith(' |')){const rows=[];
   while(i<lines.length&&lines[i].startsWith('| ')&&lines[i].endsWith(' |')){rows.push(lines[i].slice(2,-2).split(/(?<!\\)\|/).map(c=>words(c.trim())));i++}
   blocks.push({kind:'table',rows:rows.filter((row,n)=>n!==1||row.some(c=>c!=='---'))})}
  else{const quote=line.startsWith('>'),said=[];
   while(i<lines.length&&lines[i].trim()&&lines[i].startsWith('>')===quote&&!(said.length&&/^(?:`{3,}[\w+-]*|#{1,6} .*|---| *(?:- |\d+\. ).*|\| .* \|)$/.test(lines[i]))){said.push(quote?lines[i].replace(/^> ?/,''):lines[i]);i++}
   blocks.push({kind:quote?'quote':'text',text:said.map(part=>words(part.replace(/  $/,''))).join('\n')})}}
 return blocks}
export function pageMarkdown(root){if(!root)return'';
 const skip='script,style,template,noscript,[hidden],[aria-hidden="true"],dialog:not([open]),[data-ui-chrome],[data-chrome-adopted],.ui-door-foot,.ui-chrome',
  abs=u=>{try{return new URL(u,root.baseURI||location.href).href}catch{return u}},clean=t=>t.replace(/\s+/g,' '),
  label=n=>(n.getAttribute('aria-label')||n.getAttribute('title')||n.getAttribute('alt')||'').trim(),
  kids=(n,f)=>[...n.childNodes].map(f).join(''),
  inline=n=>{if(n.nodeType===3)return clean(n.nodeValue).replace(/([\\`*_\[\]])/g,'\\$1');if(n.nodeType!==1||n.matches(skip))return'';
   const t=n.localName,x=()=>kids(n,inline).trim();
   if(t==='br')return'  \n';if(t==='strong'||t==='b'){const v=x();return v?'**'+v+'**':''}if(t==='em'||t==='i'){const v=x();return v?'*'+v+'*':''}
   if(t==='code'||t==='kbd'||t==='samp')return'`'+n.textContent.replace(/`/g,'ˋ')+'`';
   if(t==='a'){const v=x()||label(n),h=n.getAttribute('href');return!h||h==='#'||/^javascript:/i.test(h)?v:'['+v+']('+abs(h)+')'}
   if(t==='img'){const src=n.getAttribute('src')||'';return'!['+label(n)+']('+(/^data:/i.test(src)?'':abs(src))+')'}
   if(t==='math')return'`'+clean(n.textContent).trim()+'`';
   if(t==='svg'||t==='canvas'||t==='video'||t==='audio'||t==='iframe'){const v=label(n);return v?'['+v+']':''}
   if(t==='input'){return n.type==='checkbox'||n.type==='radio'?(n.checked?'[x]':'[ ]'):n.type==='hidden'||n.type==='file'||n.type==='password'?'':clean(n.value)}
   if(t==='select')return clean(n.selectedOptions[0]?.textContent||'');if(t==='textarea')return clean(n.value);
   return kids(n,inline)},
  cell=n=>kids(n,inline).trim().replace(/\|/g,'\\|').replace(/\n/g,' ')||' ',
  table=n=>{const rows=[...n.querySelectorAll('tr')].filter(r=>r.closest('table')===n).map(r=>[...r.children].map(cell));if(!rows.length)return'';
   const width=Math.max(...rows.map(r=>r.length)),line=r=>'| '+[...r,...Array(width-r.length).fill(' ')].join(' | ')+' |';
   return[line(rows[0]),line(Array(width).fill('---')),...rows.slice(1).map(line)].join('\n')+'\n\n'},
  list=(n,depth)=>[...n.children].filter(li=>li.localName==='li'&&!li.matches(skip)).map((li,i)=>{
    const own=[...li.childNodes].filter(c=>!(c.nodeType===1&&(c.localName==='ul'||c.localName==='ol'))).map(inline).join('').trim(),
     nested=[...li.children].filter(c=>c.localName==='ul'||c.localName==='ol').map(c=>list(c,depth+1)).join('');
    return'  '.repeat(depth)+(n.localName==='ol'?(i+1)+'. ':'- ')+own+'\n'+nested}).join(''),
  block=n=>{if(n.nodeType===3){const v=clean(n.nodeValue).trim();return v?inline(n).trim()+'\n\n':''}if(n.nodeType!==1||n.matches(skip))return'';
   const t=n.localName,h=/^h([1-6])$/.exec(t);
   if(h){const v=kids(n,inline).trim();return v?'#'.repeat(Number(h[1]))+' '+v+'\n\n':''}
   if(t==='p'||t==='summary'||t==='figcaption'||t==='label'||t==='button'||t==='output'){const v=kids(n,inline).trim();return v?(t==='summary'?'**'+v+'**':v)+'\n\n':''}
   if(t==='ul'||t==='ol'){const v=list(n,0);return v?v+'\n':''}if(t==='table')return table(n);if(t==='hr')return'---\n\n';
   if(t==='pre'){const lang=/(?:^|\s)language-([\w+-]+)/.exec((n.querySelector('code')||n).className||'')?.[1]||'',v=n.textContent.replace(/\n$/,'');
    const fence='`'.repeat(Math.max(3,...(v.match(/`+/g)||[]).map(m=>m.length+1)));return fence+lang+'\n'+v+'\n'+fence+'\n\n'}
   if(t==='blockquote'){const v=kids(n,block).trim();return v?v.split('\n').map(l=>'> '+l).join('\n')+'\n\n':''}
   if(t==='math'||t==='img'||t==='svg'||t==='canvas'||t==='video'||t==='audio'||t==='iframe'||t==='input'||t==='select'||t==='textarea'||t==='a'||t==='span'||t==='strong'||t==='em'||t==='code'||t==='b'||t==='i'){const v=inline(n).trim();return v?v+'\n\n':''}
   const flow=[...n.childNodes].some(c=>c.nodeType===3&&c.nodeValue.trim());
   if(flow&&![...n.children].some(c=>/^(?:h[1-6]|p|ul|ol|table|pre|blockquote|div|section|article|details|figure|form|fieldset|header|footer|main|nav|aside|hr|dl)$/.test(c.localName))){const v=kids(n,inline).trim();return v?v+'\n\n':''}
   return kids(n,block)};
 return block(root).replace(/\n{3,}/g,'\n\n').trim()}
/** Native field hints on the site shell, including later views. Keep authored placeholders and never change a field's value; links keep only authored titles (no mechanical href copy, #687). */
function bindFieldHints(root=document){
 if(!root?.documentElement||!once("field-hints",root))return;
 const fields="input,textarea";
 const generatedPlaceholders=new WeakMap();
 let pageLang=root.documentElement.lang;
 const types=new Set(["text","search","tel","url","email","password","number"]);
 const clean=text=>(text||"").trim().replace(/\s+/g," ");
 const label=el=>{
  const named=clean((el.getAttribute("aria-labelledby")||"").split(/\s+/)
   .map(id=>root.getElementById(id)?.textContent).join(" "));
  return named||clean(el.getAttribute("aria-label"))||
   clean([...(el.labels||[])].map(node=>node.textContent).join(" "));
 };
 const field=el=>{
  const placeholder=el.getAttribute("placeholder");
  if((placeholder!==null&&placeholder!==generatedPlaceholders.get(el))||el.readOnly||el.disabled||
     (el.localName==="input"&&!types.has(el.type)))return;
  const lang=el.closest("[lang]:not(html)")?.lang||pageLang;
  const hint=label(el)||chromeWord(lang.toLowerCase().split("-")[0],"field-hint");
  const value=hint.length<=120?hint:hint.slice(0,119)+"…";
  if(value!==placeholder)el.setAttribute("placeholder",value);
  generatedPlaceholders.set(el,value);
 };
 const scan=node=>{
  if(node.matches?.(fields))field(node);
  node.querySelectorAll?.(fields).forEach(field);
 };
 const frame=el=>{
  if(!el.matches?.("iframe.ui-view-frame[srcdoc]"))return;
  const doc=el.contentDocument;
  if(doc?.URL.startsWith("about:srcdoc"))bindFieldHints(doc);
 };
 root.addEventListener("load",event=>frame(event.target),true);
 root.addEventListener("ui-lang",event=>{
  if(!event.detail?.lang)return;
  pageLang=event.detail.lang;
  root.querySelectorAll(fields).forEach(field);
 });
 root.querySelectorAll("iframe.ui-view-frame[srcdoc]").forEach(frame);
 scan(root);
 if(typeof MutationObserver==="undefined")return;
 new MutationObserver(records=>{
  for(const change of records)for(const node of change.addedNodes)scan(node);
 }).observe(root.documentElement,{subtree:true,childList:true});
}
/* __PSWB_OPERATION_BAR__ */
/** Mirror marked native history controls of the active studio only. No state/history/storage is carried by the chrome. */
export function bindChromeHistory(chrome){
 const menu=chrome.querySelector('[data-menu="more"]'), rows=[...chrome.querySelectorAll('[data-chrome-history-act]')], note=chrome.querySelector('[data-chrome-history-note]');
 if(!rows.length)return ()=>{};
 const sources=new Map(),adopted=new Map();let root=null,observer=null;
 const release=src=>{const [value,priority]=adopted.get(src);if(value)src.style.setProperty('display',value,priority);else src.style.removeProperty('display');delete src.dataset.chromeHistoryAdopted;adopted.delete(src)};
 const candidate=key=>{
  if(!root?.querySelectorAll||!root.isConnected)return null;
  if(root.nodeType===9&&root!==chrome.ownerDocument){
   try{const frame=root.defaultView?.frameElement;if(!frame?.isConnected||frame.closest('[hidden],[inert],[aria-hidden="true"]'))return null}catch{return null}}
  const found=[...root.querySelectorAll('button[type="button"][data-chrome-history]')].filter(src=>!chrome.contains(src)&&src.dataset.chromeHistory===key&&!src.closest('[hidden],[inert],[aria-hidden="true"]'));
  return found.length===1?found[0]:null};
 const sync=()=>{
  const next=new Set();sources.clear();
  for(const row of rows){const src=candidate(row.dataset.chromeHistoryAct);if(src){next.add(src);sources.set(row,src)}
   const unavailable=!src||src.disabled;if(row.disabled!==unavailable)row.disabled=unavailable}
  if(note){const canMove=rows.some(row=>['undo','undo-2','redo','redo-2'].includes(row.dataset.chromeHistoryAct)&&!row.disabled);
   const key=!sources.size?'history-unsupported':canMove?'':'history-empty';note.hidden=!key;
   if(key){const span=note.querySelector('span')||note;delete span.dataset.texts;span.textContent=chromeWord(chrome.lang||'ja',key)}}
  for(const src of adopted.keys())if(!next.has(src))release(src);
  for(const src of next)if(!adopted.has(src)){adopted.set(src,[src.style.getPropertyValue('display'),src.style.getPropertyPriority('display')]);src.style.setProperty('display','none','important');src.dataset.chromeHistoryAdopted=''}
 };
 for(const row of rows)row.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();sync();const src=sources.get(row);if(src&&!src.disabled&&!row.disabled){src.click();sync()}});
 menu?.addEventListener('toggle',()=>{if(menu.open)sync()});
 return (active,loading=false)=>{
  observer?.disconnect();for(const src of adopted.keys())release(src);root=loading?null:active;
  sync();
  if(root&&typeof MutationObserver!=='undefined'){observer=new MutationObserver(changes=>{if(changes.some(change=>!chrome.contains(change.target)))sync()});
   observer.observe(root,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled','hidden','inert','aria-hidden','data-chrome-history']})}
 };
}
export function bindChrome(root=document){bindFieldHints(root.ownerDocument||root);return[...root.querySelectorAll('[data-ui-chrome]')].map(el=>{if(el.hasAttribute('data-js'))return el;el.dataset.js='';
 for(const icon of el.querySelectorAll('img.ui-world-favicon')){
  const fallback=()=>icon.replaceWith('🏠');
  icon.addEventListener('error',fallback,{once:true});
  if(icon.complete&&!icon.naturalWidth)fallback();
 }
 const activateHistory=bindChromeHistory(el);
 const shut=bindMenus(el),[load,save]=stored('ui-chrome:'+el.id),kept=load(),sel=el.querySelector('[data-lang]'),page=p=>p.replace(/index\.html$/,'');let lang=el.lang;
 if(el.dataset.words)addWords(JSON.parse(el.dataset.words),true);   // 🌐 the site's own names
 // 🌐 reaches what this chrome brought along (the door's foot, 🫧, the way back) and tells the rest (sayAround).
 const mine=n=>{const c=n.closest('[data-ui-chrome],[data-ui-world]');return!c||c===el},
  say=r=>sayIn(r,lang,mine),setLang=to=>{if(!CHROME_LANGS.includes(to))return;lang=to;el.lang=to;if(sel)sel.value=to;say(document);
   for(const a of el.querySelectorAll('[data-head]')){const h=document.getElementById(a.dataset.head);if(h)a.lastChild.textContent=h.textContent.trim().slice(0,40)}   // 🗒️ says the sections as they read now
   sayAround(to,mine)};
 bindTheme(el);   // 🎨 its controls are in ⚙️
 // The screen font is a single presentation preference, independent of theme, authored text and code.
 const font=el.querySelector('[data-ui-font-switch]'),[readFont,writeFont]=keeper('pswb-ui-font'),
  fontMedia=font&&window.matchMedia('screen'),fontPrint={active:false},fontStacks={gothic:'"Hiragino Kaku Gothic ProN","Noto Sans CJK JP","Noto Sans JP",sans-serif',
   mincho:'"Hiragino Mincho ProN","Noto Serif CJK JP","Noto Serif JP","MS Mincho",serif'},
  applyFontTo=(root,value)=>{const chosen=Object.hasOwn(fontStacks,value)?value:'';
   if(chosen)root.dataset.uiFont=chosen;else delete root.dataset.uiFont;
   if(chosen&&fontMedia.matches&&!fontPrint.active)root.style.setProperty('--ui-font',fontStacks[chosen]);else root.style.removeProperty('--ui-font');return chosen},
  applyFont=value=>{const chosen=applyFontTo(document.documentElement,value);if(font)font.value=chosen;return chosen};
 if(font)applyFont(readFont());
 const tableSpacing=el.querySelector('[data-ui-table-spacing-switch]'),[readTableSpacing,writeTableSpacing]=keeper('pswb-table-spacing'),
  applyTableSpacing=value=>{if(!tableSpacing)return;const chosen=[...tableSpacing.options].some(o=>o.value===value)?value:tableSpacing.dataset.default;
   tableSpacing.value=chosen;document.documentElement.dataset.uiTableSpacing=chosen;return chosen};
 if(tableSpacing)applyTableSpacing(readTableSpacing());
 bindHeaderFace(el);
 // 🫧 One style for the origin's header face; flat is the default, colors stay in their existing part picker.
 const faceStyle=el.querySelector('[data-chrome-face-style]');
 if(faceStyle){const [readStyle,writeStyle]=keeper('pswb-face-style'),
  applyFaceStyle=value=>{const chosen=value==='solid'?'solid':'flat';faceStyle.value=chosen;
   if(chosen==='solid')document.documentElement.dataset.uiFaceStyle=chosen;
   else delete document.documentElement.dataset.uiFaceStyle;return chosen};
  applyFaceStyle(readStyle());faceStyle.addEventListener('change',()=>{
   const chosen=applyFaceStyle(faceStyle.value);writeStyle(chosen==='flat'?null:chosen)})}
 // 🫧 ⚙️'s row of the round face's parts: 🎨 paints the page's --ui-gaze-<part> (every 🫧 here follows), 🧽 puts a part back; only the
 // parts that differ from their default are kept, in this browser, for every page of this origin (pswb-face), as 🎨 is.
 for(const row of el.querySelectorAll('[data-chrome-face]')){const style=document.documentElement.style,[readFace,writeFace]=keeper('pswb-face');let saved={};try{saved=JSON.parse(readFace())||{}}catch{}
  bindObjectPartColors(row.querySelector('[data-object-part-scope]').dataset.objectPartScope,JSON.parse(row.dataset.parts),{root:row,saved,
   paint:(part,hex)=>hex?style.setProperty('--ui-gaze-'+part.id,hex):style.removeProperty('--ui-gaze-'+part.id),
   onChange:changed=>writeFace(Object.keys(changed).length?JSON.stringify(changed):null)})}
 // 📜 Only a host's explicitly registered keys are portable, even when other sites share its origin. keys is a list, or groups of them
 // ({"🎨 設定": [...]}: a ☑️ each, what is left unticked stays out); a key ending in * is every key that starts so.
 let spellBusy=false,spellEpoch=0,spellKitLoad=null;
 const siteSpell=el.querySelector('[data-menu="settings"] [data-spell-config]'),
  spellConfig=spell=>{const c=JSON.parse(spell.dataset.spellConfig);return{...c,groups:Array.isArray(c.keys)?[['',c.keys]]:Object.entries(c.keys)}},
  spellHas=(keys,key)=>keys.some(k=>k.endsWith('*')?key.startsWith(k.slice(0,-1)):k===key),
  spellSelected=spell=>{const{groups}=spellConfig(spell),out=new Set([...spell.querySelectorAll('[data-spell-group]')].filter(c=>!c.checked).map(c=>c.value));return groups.filter(([name])=>!out.has(name))},
  spellHeld=spell=>spellSelected(spell).map(([name,keys])=>[name,Object.fromEntries(
    keys.flatMap(k=>k.endsWith('*')?keeper(k)[2]().filter(key=>spellHas([k],key)).sort():[k]).map(k=>[k,keeper(k)[0]()]).filter(([,v])=>v!==null))]).filter(([,values])=>Object.keys(values).length),
  spellState=(spell,held=spellHeld(spell))=>({'📜':Object.assign({},...held.map(([,values])=>values)),scope:spellConfig(spell).scope}),
  // 🔳 The site's code module (drawQR, readQR, zlibSync, unzlibSync, and its deflate dictionary when it exports one), loaded at the first press that needs it: the one
  // thing this module ever loads, only for a site that names it. A failed load is tried again.
  spellKit=async({module})=>{if(!module)return null;
   return spellKitLoad??=import(new URL(module,document.baseURI).href).then(kit=>({...kit,dictionary:kit.dictionary&&new TextEncoder().encode(kit.dictionary)})).catch(error=>{spellKitLoad=null;throw error})},
  spellFile=spell=>({schema:'pswb-page-save/1',title:document.title,url:location.href,saved:new Date().toISOString(),state:spellState(spell)}),
  // The entries of a spell in any alphabet, of the address a QR code holds (…#spell=digits) or of 💾's JSON; an Error when it is not this site's.
  spellRead=async(spell,text)=>{const config=spellConfig(spell),at=text.trimStart().startsWith('{')?-1:text.indexOf('#spell='),line=at<0?text.trim():text.slice(at+7);let got=null;
   if(line.startsWith('{')){const saved=JSON.parse(line);got=saved?.schema==='pswb-page-save/1'?saved.state:null}
   else{const kit=await spellKit(config).catch(()=>null);
    for(const n of line.startsWith("v2:")?["decimal-v2"]:/^[0-9\s]+$/.test(line)?[10]:/[\u4e00-\u9fff]/.test(line)?[4096]:[64,"kana",128,4096]){try{got=await saveState(line,n,kit);break}catch{}}}
   const values=got&&typeof got==='object'&&Object.hasOwn(got,'📜')?got['📜']:null;
   if(!values||got.scope!==config.scope||typeof values!=='object'||Array.isArray(values))throw new Error('not a spell of this site');   // 📜 the one way, nothing passed on
   const entries=Object.entries(values);
   if(entries.some(([key,value])=>typeof value!=='string'||!config.groups.some(([,keys])=>spellHas(keys,key))))throw new Error('unregistered spell data');
   return entries},
  spellPut=(entries,tell)=>{
   const slots=entries.map(([key,value])=>[keeper(key),value]),old=slots.map(([[read]])=>read()),written=[];
   for(const [[,write],value] of slots){if(!write(value))break;written.push(write)}
   if(written.length===slots.length)return true;
   // Free up space first (an over-quota write may have failed), then put back the originals.
   let complete=true;
   for(const write of written)complete=write(null)&&complete;
   written.forEach((write,i)=>{if(old[i]!==null)complete=write(old[i])&&complete});
   tell('⚠️ '+chromeWord(lang,complete?'spell-failed':'spell-partial'));return false},
  spellSay=(spell,text)=>{spell.querySelector('[data-spell-said]').textContent=text},
  spellName=name=>sayWord(lang,name)??name,
  // What a QR code, a photo, a file or an address brought: into the box, said, and nothing changes until 🔮.
  spellOffer=async(spell,text,still=()=>true)=>{const entries=await spellRead(spell,text).catch(()=>null);if(!entries||!still())return false;
   const at=text.trimStart().startsWith('{')?-1:text.indexOf('#spell='),names=spellConfig(spell).groups.filter(([name,keys])=>name&&entries.some(([key])=>spellHas(keys,key))).map(([name])=>spellName(name));
   spell.querySelector('[data-spell-text]').value=at<0?text.trim():text.slice(at+7);
   spellSay(spell,'🔎 '+[...names,String(entries.length)].join(' · ')+' → 🔮 '+chromeWord(lang,'spell-ready'));return true},
  spellShow=(spell,node,note='')=>{const box=spell.querySelector('[data-spell-dialog]');
   box.querySelector('[data-spell-view]').replaceChildren(node);box.querySelector('[data-spell-note]').textContent=note;if(!box.open)box.showModal();return box};

 el.addEventListener('click',async e=>{const b=e.target.closest('[data-spell]'),spell=b?.closest('[data-spell-config]');
  if(!spell||spellBusy||spell.hidden)return;
  const config=spellConfig(spell),box=spell.querySelector('[data-spell-text]'),kinds=spell.querySelector('[data-spell-kinds]'),epoch=spellEpoch,act=b.dataset.spell,
   active=()=>spell.isConnected&&!spell.hidden&&(!spell.hasAttribute('data-artifact-spell')||epoch===spellEpoch),
   tell=text=>{if(active())spellSay(spell,text)};
  spellBusy=true;tell('');
  try{
   // Only an explicit export asks registered active editors to commit their pending draft.
   if(['write','file','qr'].includes(act)&&!document.dispatchEvent(new CustomEvent('pswb-before-backup',{cancelable:true,detail:{scope:config.scope,keys:spellSelected(spell).flatMap(([,keys])=>keys)}})))throw new Error('pending draft could not be saved');
   if(act==='write'){const kit=await spellKit(config).catch(()=>null),state=spellState(spell),text=await saveText(state,["kana","decimal-v2"].includes(kinds.value)?kinds.value:Number(kinds.value),kit);
    if(active()){box.value=text;tell('📜 '+Object.keys(state['📜']).length)}}
   else if(act==='file'){const a=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify(spellFile(spell),null,1)],{type:'application/json'}));
    a.href=url;a.download=config.scope+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);tell('💾 '+a.download)}
   else if(act==='qr'){   // 🔳 this page's address with the spell after its #: a camera app opens the site there, and what follows # is never sent
    const kit=await spellKit(config),held=spellHeld(spell),here=location.href.split(/[?#]/)[0].replace(/index\.html$/,'')+'#spell=',
     draw=async groups=>{const mode=kinds.value==="decimal-v2"?"decimal-v2":10,text=await saveText(spellState(spell,groups),mode,kit);
      const at=mode===10?0:text.lastIndexOf(":")+1;return kit.drawQR([[here+text.slice(0,at),'Byte'],[text.slice(at),'Numeric']]);};
    let fit=held,qr=await draw(held);const over=[];
    if(!qr){fit=[];for(const group of held){const next=await draw([...fit,group]);if(next){fit.push(group);qr=next}else over.push(spellName(group[0]))}}   // one code: what does not fit is said, never dropped in silence
    const left=over.length?'🚫 '+chromeWord(lang,'spell-over')+' '+over.filter(Boolean).join(' · ')+' → 💾':'';tell(left||'🔳 '+Object.keys(spellState(spell,fit)['📜']).length);
    if(fit.length){const view=document.createElement('div');view.innerHTML=qr;view.className='ui-chrome-spell-code';
     view.setAttribute('role','img');view.setAttribute('aria-label',chromeWord(lang,'spell-qr'));
     spellShow(spell,view,[fit.map(([name])=>spellName(name)).filter(Boolean).join(' · '),'⚠️ '+chromeWord(lang,'spell-inside'),left].filter(Boolean).join('\n'))}}
   else if(act==='camera'){
    // A detached camera source: only the decoded code, never the raw image, reaches the dialog.
    const label=document.createElement('p');label.textContent='🔎 '+chromeWord(lang,'spell-camera');label.setAttribute('role','status');
    const box=spellShow(spell,label),cameraActive=()=>box.open&&active()&&epoch===spellEpoch;
    let endScan;const stopped=new Promise(resolve=>{endScan=()=>resolve(false)});
    const camera=cameraSession({root:spell,view:globalThis.uiViews?.current,facing:'environment',width:1920,height:1080,active:cameraActive,
      changed:state=>{if(state==='idle'||state==='unavailable')endScan()}});
    const stop=()=>{camera.stop();endScan()},canvas=document.createElement('canvas'),
      scanLive=()=>cameraActive()&&camera.state==='live'&&camera.source!==null;
    box.addEventListener('close',stop,{once:true});
    try{if(!await Promise.race([camera.start(),stopped])){if(cameraActive()&&camera.state==='unavailable')tell('📷 ⚠️ '+chromeWord(lang,'spell-camera-off'));return}
     const kit=await Promise.race([spellKit(config),stopped]);if(!scanLive())return;
     while(scanLive()){const video=camera.source;if(!video)break;
      if(video.videoWidth){let text;
       // Only the decoded text may survive this synchronous scan, including
       // a failed read, before any validation or the next camera interval.
       try{text=kit.readQR(framePixels(video,video.videoWidth,video.videoHeight,canvas));}
       finally{canvas.width=0;canvas.height=0;}
       // A decoded candidate is valid only while this very camera is still live.
       if(text!==null){if(await Promise.race([spellOffer(spell,text,scanLive),stopped]))break;if(scanLive())box.querySelector('[data-spell-note]').textContent='⚠️ '+chromeWord(lang,'spell-wrong')}}
      await Promise.race([new Promise(resolve=>setTimeout(resolve,80)),stopped])}
    }catch{if(scanLive())tell('📷 ⚠️ '+chromeWord(lang,'spell-camera-off'))}finally{camera.dispose();canvas.width=0;canvas.height=0;box.removeEventListener('close',stop);if(box.open)box.close()}}
   else{const entries=await spellRead(spell,box.value);if(active()&&spellPut(entries,text=>tell('🔮 '+text)))location.reload()}
  }catch{tell('⚠️ '+chromeWord(lang,act==='cast'?'spell-wrong':'spell-off'))}finally{spellBusy=false}});
 // 🖼️ A photo or a screenshot of the code, read here at a few sizes, or 💾's file.
 el.querySelector('[data-spell-file]')?.addEventListener('change',async e=>{const file=e.target.files[0],spell=siteSpell;e.target.value='';if(!file||spellBusy)return;spellBusy=true;spellSay(spell,'');
  try{let text=null;
   if(file.type.startsWith('image/')){const kit=await spellKit(spellConfig(spell)),image=await createImageBitmap(file),most=Math.max(image.width,image.height);
    for(const scale of new Set([1600,960,2400,640].map(side=>Math.min(most<800?2:1,side/most)))){text=kit.readQR(framePixels(image,image.width*scale,image.height*scale));if(text!==null)break}
    image.close();if(text===null){spellSay(spell,'🖼️ ⚠️ '+chromeWord(lang,'spell-none'));return}}
   else text=await file.text();
   if(!await spellOffer(spell,text))spellSay(spell,'⚠️ '+chromeWord(lang,'spell-wrong'))
  }catch{spellSay(spell,'⚠️ '+chromeWord(lang,'spell-off'))}finally{spellBusy=false}});
 siteSpell?.querySelector('[data-spell-dialog]')?.addEventListener('keydown',e=>{if(e.key==='Escape')e.stopPropagation()});   // Escape shuts the code, not ⚙️ behind it
 // 🔳 The address of a QR code (…#spell=digits): it leaves the address bar, ⚙️ opens on it, and it waits for 🔮.
 const spellLand=async()=>{if(!location.hash.startsWith('#spell='))return;const text=location.hash;history.replaceState(history.state,'',location.pathname+location.search);
  const menu=siteSpell.closest('.ui-world-menu');shut(menu);menu.open=true;siteSpell.open=true;if(!await spellOffer(siteSpell,text))spellSay(siteSpell,'⚠️ '+chromeWord(lang,'spell-wrong'));siteSpell.scrollIntoView({block:'nearest'})};
 if(siteSpell){addEventListener('hashchange',spellLand);queueMicrotask(spellLand)}
 // 🧰 What the rows stand in for hides once this runs (data-replaces). A view of a screen (a panel, a framed app) brings its own rows:
 // in ⚙️ and ⋯ while it shows, its keys go to it, and what they replace hides there. The screen says which (ui-chrome-view: {name, root}).
 // A part of PySaiyanWeBoo's found in the view (💻 ⇄ 📱) brings its row on its own (data-chrome-auto), and a framed view takes 🎨 too.
 // 📋 🕘 What was copied (pswb-copied) or typed into the page's fields, newest first, as Python's session_clip_save keeps it;
 // kept in this browser (keeper), so a reload or another page of the site keeps it, and 🧹 lets it go.
 const COPIES='textarea[data-chrome-copy],pre[data-chrome-copy],a[data-chrome-copy],button[data-chrome-copy]',
  clipMenu=el.querySelector('[data-menu="clip"]'),heldList=clipMenu?.querySelector('[data-clip-held]'),clipSaid=t=>{const o=clipMenu?.querySelector('[data-clip-said]');if(o)o.textContent=t};
 const[heldRead,heldWrite]=keeper('pswb-clip');
 let held=(()=>{try{const v=JSON.parse(heldRead());return Array.isArray(v)?v.filter(t=>typeof t==='string'&&t&&t.length<=SESSION_CLIP_MAX_CHARS).slice(0,SESSION_CLIP_MAX_ENTRIES):[]}catch{return[]}})();
 const drawHeld=()=>{heldWrite(held.length?JSON.stringify(held):null);if(!heldList)return;heldList.replaceChildren(...held.map((t,i)=>{const li=document.createElement('li'),a=document.createElement('button'),line=t.replace(/\s+/g,' ').trim();
   a.type='button';a.dataset.clipCopy=String(i);a.title=t.slice(0,512);a.textContent='🕘 '+(line.slice(0,64)||'␣');li.append(a);return li}));
  clipMenu.querySelector('[data-clip-clear]').hidden=!held.length},
  keep=e=>{const text=e.detail?.text;if(typeof text!=='string')return;held=sessionClipSave(held,text)[0];drawHeld()},
  // ✏️ a field's text once it is changed: never a secret (a password, a one-time code, a card: any autocomplete token says so) or
  // data-chrome-private; autocomplete="off" only turns the browser's suggestions off (a search box, a name), so it is kept
  typed=e=>{const f=e.target;if(e[Symbol.for('pswb.historyReplay')]||!f?.matches?.('textarea,input:is([type=text],[type=search],[type=url],[type=number],:not([type]))')||el.contains(f)||f.readOnly||f.closest('[data-chrome-private]'))return;
   if(/(^|\s)(one-time-code|cc-|current-password|new-password)/i.test(f.getAttribute('autocomplete')||''))return;
   const text=f.value.trim();if(text)keep({detail:{text}})},
  listen=doc=>{if(doc?.addEventListener&&once('clip:'+el.id,doc)){doc.addEventListener('pswb-copied',keep);doc.addEventListener('change',typed)}},
  clip=async(at,read)=>{const tell=t=>{const o=at.closest('[data-menu]')?.querySelector('[data-clip-said],[data-share-said]');if(o)o.textContent=t};   // 📋 its own, ⋯ the page's
   tell('');try{await copyText(read());if(at.isConnected)tell('📋 ✅')}catch{if(at.isConnected)tell('📋 ⚠️')}};
 listen(document);drawHeld();
 heldList?.addEventListener('click',e=>{const a=e.target.closest('[data-clip-copy]');if(!a)return;e.preventDefault();e.stopPropagation();const t=held[Number(a.dataset.clipCopy)];if(t!==undefined)clip(heldList,()=>t)});
 clipMenu?.querySelector('[data-clip-clear]').addEventListener('click',e=>{e.stopPropagation();held=[];drawHeld();clipSaid('🧹 ✅')});
 const hide=(root,sel)=>{if(sel)for(const n of root.querySelectorAll(sel)){n.hidden=true;n.style.setProperty('display','none','important')}};   // CSSOM: a frame's CSP allows it
 const hostFormats=(el.dataset.pageFormats??'markdown,html,json').split(',').filter(Boolean);
 let view=null,shownName=null,activeFormats=hostFormats,artifactMode=el.hasAttribute('data-page-formats')||!!el.querySelector('[data-artifact-spell-root]');
 const tint=()=>{const doc=view&&(view.ownerDocument||view),b=doc&&doc!==document&&doc.body,top=document.body;if(!b)return;   // 🎨 into a framed view
  if(font)applyFontTo(doc.documentElement,document.documentElement.dataset.uiFont);
  if(tableSpacing)doc.documentElement.dataset.uiTableSpacing=document.documentElement.dataset.uiTableSpacing;
  if(b.dataset.uiThemePage===undefined)b.dataset.uiThemePage=b.dataset.uiTheme||'';
  if(top.dataset.uiThemeChosen!==undefined){b.dataset.uiThemeChosen=top.dataset.uiThemeChosen;b.dataset.uiTheme=top.dataset.uiThemeChosen}else{delete b.dataset.uiThemeChosen;b.dataset.uiTheme=b.dataset.uiThemePage}},
  // Adopt opt-in PSWB guide openers, not their contents or behavior.
  helpSources='button[data-chrome-help="hint"],button[data-chrome-help="manual"]',
  helpTarget=(root,src)=>{const target=src.ownerDocument.getElementById(src.getAttribute('aria-controls')||'');
   return target&&root.contains(target)&&target.matches(src.dataset.chromeHelp==='hint'?'[data-ui-tour]':'dialog[data-ui-sheet]')?target:null},
  closeHelp=root=>{for(const src of root.querySelectorAll(helpSources)){const target=helpTarget(root,src);if(!target)continue;
   if(target.matches('dialog[open]'))target.close('replaced');
   for(const dialog of target.querySelectorAll('dialog[open]'))dialog.close('replaced')}},
  // ❓ the view's manuals (sheet_html) and 💡 its hints (tour_html) in their own side menus, each shown while the view has one;
  // with one, its emoji opens it at once
  helpMenus={manual:'help',hint:'hint'},
  adoptHelp=()=>{for(const n of el.querySelectorAll('[data-chrome-help-row]'))n.remove();
   const root=view||document;
   for(const src of root.querySelectorAll(helpSources)){
    const menu=el.querySelector('[data-menu="'+helpMenus[src.dataset.chromeHelp]+'"]'),panel=menu?.querySelector('.ui-world-panel');
    if(!panel||el.contains(src)||src.disabled||src.closest('[hidden],[aria-hidden="true"]')||!helpTarget(root,src))continue;
    const rows=document.createElement('ul'),li=document.createElement('li'),a=document.createElement('button');
    rows.className='ui-world-rows';rows.dataset.chromeHelpRow=src.dataset.chromeHelp;
    a.type='button';a.setAttribute('aria-haspopup','dialog');a.textContent=src.textContent.trim();
    a.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();
     if((view||document)!==root||!src.isConnected||src.disabled||src.closest('[hidden],[aria-hidden="true"]')||!helpTarget(root,src))return;
     shut();menu.querySelector('summary')?.focus();src.click()});
    li.append(a);rows.append(li);panel.append(rows);
    src.style.setProperty('display','none','important');src.dataset.chromeAdopted='';
   }
   for(const kind of Object.values(helpMenus)){const menu=el.querySelector('[data-menu="'+kind+'"]');
    if(menu){menu.hidden=!menu.querySelector('[data-chrome-help-row]');if(menu.hidden)menu.open=false}}},
  // 🧭 Another view (a route change, its loading included) closes the side's open menus, 💬 aside, and clears what 💾 📂 said, so no
  // menu stays over the next view with the last one's rows or words (myon-bioinformatics.github.io#808).
  host=(name,root,loading=false)=>{spellEpoch++;el.toggleAttribute('data-ui-view-loading',loading);
  if((name??null)!==shownName){shownName=name??null;shut(el.querySelector('[data-menu=chat]'));for(const o of el.querySelectorAll('[data-save-said],[data-open-said]'))o.textContent=''}if(view&&view!==(root||document))closeHelp(view);listen(root?.ownerDocument||root);
  for(const n of el.querySelectorAll('[data-chrome-hosted]'))n.remove();view=root||document;
  const own=loading?[]:[...el.querySelectorAll('template[data-chrome-view]')].filter(t=>t.dataset.chromeView===name),
   auto=loading?[]:[...el.querySelectorAll('template[data-chrome-auto]')].filter(t=>view.querySelector(t.dataset.chromeAuto));
  activeFormats=loading?[]:own[0]?.dataset.pageFormats!==undefined?own[0].dataset.pageFormats.split(',').filter(Boolean):hostFormats;
  const ownSpell=!!own[0]?.content.querySelector('[data-artifact-spell]');
  for(const n of el.querySelectorAll('[data-artifact-spell-root]')){n.hidden=!!(name&&name!=='home')||ownSpell;if(n.hidden){n.open=false;n.querySelector('[data-spell-text]').value=''}}
  artifactMode=el.hasAttribute('data-page-formats')||own[0]?.dataset.pageFormats!==undefined||ownSpell||!!el.querySelector('[data-artifact-spell-root]');
  for(const t of[...own,...auto]){for(const part of t.content.querySelectorAll('[data-chrome-slot]')){const panel=el.querySelector('[data-menu="'+part.dataset.chromeSlot+'"] .ui-world-panel');
   if(panel)for(const n of part.children){const c=n.cloneNode(true),k=c.querySelector('[data-chrome-action]')?.dataset.chromeAction;   // a key once: a declared row wins
    if(k&&auto.includes(t)&&el.querySelector('[data-chrome-hosted] [data-chrome-action="'+k+'"]'))continue;c.dataset.chromeHosted='';panel.append(c)}}hide(view,t.dataset.replaces)}
  adopt();adoptHelp();tint();activateHistory(view,loading);say(el);showSwitches()},
  // 📂 💾 A page's own way in and out moves into the header: what it marks data-chrome-io="label" is listed in 📂 (a file input) or
  // 💾 (a save link, a download button) while it shows, and the page's own control is put out of sight. The row works that control:
  // the chosen files are given to the input (its change is the page's to hear), the save control is pressed. A row is there only
  // while its control could be used (not hidden, not disabled, a link with an address, not inside a hidden part of the page, where a
  // file input may hide itself); 📂 shows only while it has a row.
  // 📋 Copies go to 📋, above 🕘 (_chrome_clip_html): a text field stays and its row copies what it holds now,
  // a link leaves for 🔗 (open) and 📋 (its address), a button leaves and its row presses it (what it copies is kept below the rows).
  // ⋯ A copy also marked data-chrome-share (a map's point and its Maps addresses) is listed in ⋯ instead, above the page's address, quote and X.
  // Keep a native proxy row while its source and its presentation stay the same: opening a details menu
  // dispatches toggle asynchronously, and deleting a focused button or an open file picker there loses the operation.
  ioRows=new Map(),
  adopt=()=>{const next=new Map();
   const root=view&&view!==document?(view.body||view):document;
   const copyable=src=>!src.disabled&&!src.closest('[hidden],[aria-hidden="true"]')&&src.dataset.chromeCopy.trim();
   for(const n of root.querySelectorAll('[data-chrome-twin]'))if(!el.contains(n)&&el.querySelector('[data-clip-held]')){n.style.display='none';n.dataset.chromeAdopted=''}
   for(const src of root.querySelectorAll('[data-chrome-io],button[data-chrome-share]:not([data-chrome-copy]),'+COPIES)){if(el.contains(src))continue;
    const copy=src.matches(COPIES),text=copy&&src.matches('textarea,pre'),file=!copy&&src.matches('input[type=file]'),shared=src.hasAttribute('data-chrome-share'),
     panel=el.querySelector('[data-menu="'+(file?'open':shared?'more':copy?'clip':'save')+'"] .ui-world-panel');if(!panel)continue;
    if(text){if(!copyable(src))continue}   // an explicitly declared text source stays visible; only its action belongs in the side
    else{
     for(const own of[src.closest('label')||src,...(src.id?root.querySelectorAll('label[for="'+CSS.escape(src.id)+'"]'):[])]){own.style.display='none';own.dataset.chromeAdopted=''}   // out of sight, and out of what 💾 says is shown
     if(!file&&(src.hidden||src.disabled||src.matches('a:not([href])')||copy&&!copyable(src)))continue;
     if(src.parentElement?.closest('[hidden],[aria-hidden="true"]'))continue;}   // a file input may hide itself, but not the part of the page it is in (another choice, a section not yet shown)
    if(file&&src.disabled)continue;
    const below=(copy||shared)?panel.querySelector(shared?':scope>[data-share-rows]':':scope>[data-clip-held]'):null,
     key=JSON.stringify([copy,text,file,shared,src.tagName,src.dataset.chromeIo,src.dataset.chromeCopy,src.dataset.chromeShare,
      file?src.accept:null,file?src.multiple:null,file?src.getAttribute('capture'):null,copy&&src.matches('a')?src.href:null]),
     old=ioRows.get(src);
    if(old&&old.panel===panel&&old.key===key&&old.rows.parentElement===panel){next.set(src,{...old,below});continue}
    const rows=document.createElement('ul'),li=document.createElement('li');rows.className='ui-world-rows';rows.dataset.chromeIoRow='';rows.append(li);
    if(file){const label=document.createElement('label'),input=document.createElement('input');label.className='ui-chrome-load';label.textContent=src.dataset.chromeIo;
     input.type='file';input.accept=src.accept;input.multiple=src.multiple;if(src.hasAttribute('capture'))input.setAttribute('capture',src.getAttribute('capture'));label.append(input);li.append(label);
     input.addEventListener('change',()=>{if(!input.files.length)return;const win=src.ownerDocument.defaultView,given=new win.DataTransfer();
      for(const f of input.files)given.items.add(f);input.value='';src.files=given.files;
      for(const type of['input','change'])src.dispatchEvent(new win.Event(type,{bubbles:true}));shut()})}
    else{const a=document.createElement('button'),link=copy&&src.matches('a');a.type='button';a.textContent=copy?(link?'🔗 ':'📋 ')+src.dataset.chromeCopy:shared?'📲 '+src.dataset.chromeShare:src.dataset.chromeIo;li.append(a);
     if(text){a.dataset.chromeCopyRow='';a.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();
      clip(a,()=>{if(!src.isConnected||!copyable(src))throw new Error('copy source unavailable');return src.matches('textarea')?src.value:src.textContent})})}
     else if(link){const b=document.createElement('button');b.type='button';b.className='ui-chrome-clip-copy';b.textContent='📋';b.dataset.chromeCopyRow='';
      b.setAttribute('aria-label','📋 '+src.dataset.chromeCopy);b.title=src.href;li.append(b);
      b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();clip(b,()=>{if(!src.isConnected||!src.href)throw new Error('link gone');return src.href})});
      a.addEventListener('click',e=>{e.preventDefault();src.click();shut()})}
     else if(copy){a.dataset.chromeCopyRow='';a.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();const o=panel.querySelector('[data-clip-said],[data-share-said]');if(o)o.textContent='';src.click()})}   // the page copies; 🕘 keeps what it copied
     else{if(shared)a.dataset.chromeShareAction='';a.addEventListener('click',e=>{e.preventDefault();src.click();shut()})}}
    next.set(src,{key,panel,rows,below})}
   for(const [src,old] of ioRows)if(next.get(src)?.rows!==old.rows)old.rows.remove();
   // Place rows in the current source order, without detaching those already in place.
   const tails=new Map();
   for(const row of [...next.values()].reverse()){const {panel,rows,below}=row,tail=tails.has(panel)?tails.get(panel):below;
    if(rows.parentElement!==panel||rows.nextElementSibling!==tail)panel.insertBefore(rows,tail);tails.set(panel,rows)}
   ioRows.clear();for(const [src,row] of next)ioRows.set(src,row);
   const saving=el.querySelector('[data-menu="save"]'),opening=el.querySelector('[data-menu="open"]');
   const ownJson=!!saving?.querySelector('[data-chrome-action="json"]');
   for(const a of saving?.querySelectorAll('[data-save]')||[])a.parentElement.hidden=!activeFormats.includes(a.dataset.save)||!!saving.querySelector('[data-chrome-action="'+a.dataset.save+'"]');
   const restore=opening?.querySelector('[data-save-load]');if(restore){restore.disabled=artifactMode||!activeFormats.includes('json')||ownJson;restore.closest('li').hidden=restore.disabled}
   // The native picker is visually clipped, not hidden; its label is the pointer target and focus ring.
   const hasRows=menu=>[...menu.querySelectorAll('.ui-world-rows a,.ui-world-rows li>button:not([class]),.ui-world-rows input[type=file],.ui-world-lang select,[data-artifact-spell]')].some(n=>
    !n.disabled&&!n.hidden&&!n.closest('li[hidden]')&&(!n.matches('input[type=file]')||!!n.closest('label.ui-chrome-load:not([hidden])')));
   if(opening){opening.hidden=!hasRows(opening);if(opening.hidden)opening.open=false}
   const potential=sel=>[...root.querySelectorAll(sel)].some(n=>!el.contains(n)&&!n.matches('input[type=file]'));
   if(saving){saving.hidden=!hasRows(saving)&&!potential('[data-chrome-io]');if(saving.hidden)saving.open=false}
   },   // 📂 💾 show while they have rows; 📋 and ⋯ are on every page
  send=(n,detail)=>{const to=n.closest('[data-chrome-hosted]')&&view&&view!==document?view:el,win=(to.ownerDocument||to).defaultView||window;
   to.dispatchEvent(new win.CustomEvent('ui-chrome-action',{bubbles:true,detail}))};
 // 🔘 The switches (a settings row with "on", listed under 🔘, which shows while it has one): what the visitor set is kept with 🌐 and ⭐, said on <html> as data-ui-off / data-ui-on
 // (the keys, so CSS alone can follow) and told to the page (ui-chrome-action: key, value "on" | "off").
 const switches=Object.fromEntries(Object.entries(kept.switches&&typeof kept.switches==='object'?kept.switches:{}).filter(([k,v])=>/^[a-z0-9][a-z0-9-]*$/.test(k)&&(v==='on'||v==='off'))),
  showSwitches=()=>{const framed=typeof view==='object'&&view&&(view.ownerDocument||view),roots=[document,...(framed&&framed!==document?[framed]:[])].map(d=>d.documentElement).filter(root=>root?.dataset);   // a framed view hears it too, as it follows 🎨
   for(const[v,name]of[['on','uiOn'],['off','uiOff']]){const keys=Object.keys(switches).filter(k=>switches[k]===v);for(const root of roots){if(keys.length)root.dataset[name]=keys.join(' ');else delete root.dataset[name]}}
   for(const c of el.querySelectorAll('[data-chrome-switch]'))c.checked=(switches[c.dataset.chromeSwitch]??c.dataset.default)==='on';
   const menu=el.querySelector('[data-menu="switches"]');if(menu){menu.hidden=!menu.querySelector('[data-chrome-switch]');if(menu.hidden)menu.open=false}};
 showSwitches();
 // A page whose switch is not the press alone (a consent, a first load that must finish) says what is in effect: ui-chrome-switch {key, value}. It is kept and shown, not sent back.
 document.addEventListener('ui-chrome-switch',e=>{const k=e.detail?.key,v=e.detail?.value;if(typeof k!=='string'||!/^[a-z0-9][a-z0-9-]*$/.test(k)||(v!=='on'&&v!=='off'))return;if(switches[k]!==v){switches[k]=v;save({switches})}showSwitches()});
 // A declared action row shown as-is in ⋮ (a studio's own item, history included) keeps its live disabled state: the page says ui-chrome-row-state {key, disabled} on document, as ui-chrome-switch says a switch. Shown, not sent back.
 document.addEventListener('ui-chrome-row-state',e=>{const k=e.detail?.key,d=e.detail?.disabled;if(typeof k!=='string'||!/^[a-z0-9][a-z0-9-]*$/.test(k)||typeof d!=='boolean')return;for(const b of el.querySelectorAll('[data-chrome-action="'+k+'"]'))b.disabled=d});
 el.addEventListener('change',e=>{const c=e.target.closest('[data-chrome-switch]');if(!c)return;const value=c.checked?'on':'off';switches[c.dataset.chromeSwitch]=value;save({switches});showSwitches();send(c,{key:c.dataset.chromeSwitch,value})});
 document.addEventListener('ui-chrome-view',e=>host(e.detail?.name,e.detail?.root));
 document.addEventListener('ui-view-loading',e=>host(e.detail?.name,e.detail?.root,true));
 for(const m of el.querySelectorAll('[data-menu="open"],[data-menu="save"],[data-menu="clip"],[data-menu="more"]'))m.addEventListener('toggle',()=>{if(m.open)adopt()});
 for(const m of el.querySelectorAll('[data-menu="help"],[data-menu="hint"]'))m.querySelector('summary').addEventListener('click',e=>{
  const one=m.querySelectorAll('[data-chrome-help-row] button');if(one.length===1&&!m.open){e.preventDefault();one[0].click()}});   // ❓ 💡 one: open it   // as the page is now: a save that has just become possible
 el.querySelector('[data-ui-theme-switch]')?.addEventListener('change',tint);
 font?.addEventListener('change',()=>{const picked=applyFont(font.value);writeFont(picked||null);tint()});
 tableSpacing?.addEventListener('change',()=>{const picked=applyTableSpacing(tableSpacing.value);writeTableSpacing(picked);tint()});
 if(tableSpacing)window.addEventListener('storage',e=>{if(e.key===null||e.key==='pswb-table-spacing'){applyTableSpacing(readTableSpacing());tint()}});
 if(font)window.addEventListener('storage',e=>{if(e.key===null||e.key==='pswb-ui-font'){applyFont(readFont());tint()}});
 if(font){const paintFont=()=>{applyFont(font.value);tint()};
  fontMedia.addEventListener('change',paintFont);
  window.addEventListener('beforeprint',()=>{fontPrint.active=true;paintFont()});
  window.addEventListener('afterprint',()=>{fontPrint.active=false;paintFont()})}
 // 💾 This page as a file, made here and sent nowhere: 📝 what the view shows as Markdown (pageMarkdown), 🌐 the page itself as HTML,
 // 🧾 both the Markdown and what the site keeps in this browser (the spell's registered keys, of the groups ticked in ⚙️'s 📜) as JSON,
 // which 📂 (the menu beside it: what the page takes in) takes back. A row the page declared with the same key stands in for the chrome's.
 // A row of the page's own (🎼 MIDI, 📄 Word) hears what is shown with its key: title, markdown and blocks (markdownBlocks), so
 // whoever owns that format only has to write it; the chrome makes no such file itself.
 // 📜 ui-toon: TOON is written and read by a host that claims this event (preventDefault) and answers resolve/reject (the
 // portfolio's Pyodide room runs Ironmate's dump_toon / parse_toon). With a host, 🧾 JSON becomes 📜 TOON; without one it stays JSON.
 const toonAsk=(op,input)=>new Promise((resolve,reject)=>{if(document.dispatchEvent(new CustomEvent('ui-toon',{cancelable:true,detail:{op,input,resolve,reject}})))reject(Error('no TOON host'))}),
  toonRows=()=>{if(document.dispatchEvent(new CustomEvent('ui-toon',{cancelable:true,detail:{op:'probe',resolve(){},reject(){}}})))return;
   for(const row of el.querySelectorAll('[data-save="json"],.ui-chrome-load:has([data-save-load])'))for(const n of row.childNodes)if(n.nodeType===3&&n.data.includes('🧾 JSON'))n.data=n.data.replace('🧾 JSON','📜 TOON')};
 for(const menu of el.querySelectorAll('[data-menu="save"],[data-menu="open"]'))menu.addEventListener('toggle',toonRows);
 let shownNow=null;
 const saving=el.querySelector('[data-menu="save"]');
 if(saving){const said=saving.querySelector('[data-save-said]'),
   tell=t=>{said.textContent=t},name=()=>(document.title||'page').replace(/[\\/:*?"<>|\u0000-\u001f\s]+/g,' ').trim().slice(0,80)||'page',
   shown=()=>view&&view!==document?(view.body||view):(document.querySelector('main')||document.body),
   out=(ext,text,type)=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name()+'.'+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);tell('💾 '+a.download)},
   page=(includeState=true)=>({schema:'pswb-page-save/1',title:document.title,url:location.href,lang:document.documentElement.lang||lang,saved:new Date().toISOString(),markdown:pageMarkdown(shown()),
    state:includeState&&siteSpell?spellState(siteSpell):null}),   // the groups ⚙️'s 📜 has ticked
   told=made=>'> '+made.url+' · '+made.saved+'\n\n'+made.markdown;
  shownNow=async()=>{const made=page(!artifactMode),markdown=told(made);return{title:made.title,saved:made.saved,markdown,blocks:markdownBlocks(markdown)}};
  saving.addEventListener('click',async e=>{const a=e.target.closest('[data-save]');if(!a)return;e.preventDefault();if(a.parentElement.hidden)return;tell('');
   try{const kind=a.dataset.save;
    if(kind==='html'){saving.open=false;   // as it reads now, with the address its links start from; written as text, so nothing is loaded again
     const base='<base href="'+location.href.replace(/&/g,'&amp;').replace(/"/g,'&quot;')+'">';
     out('html','<!doctype html>\n'+document.documentElement.outerHTML.replace(/<head(\s[^>]*)?>/i,m=>m+base),'text/html');return}
    const made=page(!artifactMode);
    if(kind==='json'){try{out('toon',await toonAsk('dump',made),'text/plain;charset=utf-8')}catch{out('json',JSON.stringify(made,null,1),'application/json')}return}   // 📜 a TOON host writes the original; else JSON
    out('md','# '+made.title+'\n\n'+told(made)+'\n','text/markdown')
   }catch{tell('💾 ⚠️')}});
  const heard=t=>{const o=el.querySelector('[data-open-said]');if(o)o.textContent=t};   // 📂 says its own in its own menu
  el.querySelector('[data-save-load]')?.addEventListener('change',async e=>{const file=e.target.files[0];e.target.value='';if(!file||e.target.disabled)return;const epoch=spellEpoch;heard('');
   try{const text=await file.text(),got=/^[{[]/.test(text.trimStart())?text:JSON.stringify(await toonAsk('parse',text));
    if(artifactMode||epoch!==spellEpoch||!siteSpell||!got.trimStart().startsWith('{'))throw new Error('not a save of this site');
    if(spellPut(await spellRead(siteSpell,got),t=>heard('📂 '+t)))location.reload()   // 📂 all of it or none of it
    }catch{heard('📂 ⚠️ '+chromeWord(lang,'spell-wrong'))}})}
 const sharing=el.querySelector('[data-menu="more"]');   // ⋯ shares on every page: 📲 the device's sheet, the address, a quote, X
 const commonPanel=sharing?.querySelector("[data-chrome-operation-panel]"), floatCommon=bindOperationBar(commonPanel);
 if(sharing){sharing.hidden=false;
  sharing.addEventListener("toggle",()=>{if(!sharing.open)floatCommon(false)});
  const said=sharing.querySelector('[data-share-said]'),xLink=sharing.querySelector('[data-share-x]');
  // Generic page sharing never carries query or custom fragment state (e.g. a map pin).
  const sharedPage=()=>{
   const url=new URL(location.href),hash=url.hash.slice(1);
   url.search='';
   if(!/^[a-z][a-z0-9_-]*$/i.test(hash)||!document.getElementById(hash))url.hash='';
   return {title:(document.title||'').trim(),url:url.href}
  };
  const syncX=()=>{if(xLink){const {title,url}=sharedPage();xLink.href='https://x.com/intent/tweet?'+new URLSearchParams({text:title,url})}};
  sharing.addEventListener('toggle',()=>{if(sharing.open)syncX();else if(said)said.textContent=''});
  document.addEventListener('ui-chrome-view',syncX);
  window.addEventListener('hashchange',syncX);
  for(const event of ['focus','pointerdown','click','auxclick','contextmenu'])xLink?.addEventListener(event,syncX);
  const copyShared=text=>async()=>{if(said)said.textContent='';
   try{await copyText(text(sharedPage()));if(said)said.textContent='📤 ✅'}catch{if(said)said.textContent='📤 ⚠️'}};
  sharing.querySelector('[data-share-quote]')?.addEventListener('click',copyShared(({title,url})=>title+'\n'+url));
  sharing.querySelector('[data-share-link]')?.addEventListener('click',copyShared(({url})=>url));
  const native=sharing.querySelector('[data-share-native]'),full=sharing.querySelector('[data-fullscreen]');
  // 📲 the device's own share sheet and 🖥️ full screen, where this browser has them (navigator.share, the Fullscreen API)
  if(native&&typeof navigator.share==='function'){native.hidden=false;native.addEventListener('click',()=>{shut();navigator.share(sharedPage()).catch(()=>{})})}
  if(full&&document.fullscreenEnabled){full.hidden=false;
   const pressed=()=>full.setAttribute('aria-pressed',String(!!document.fullscreenElement));pressed();document.addEventListener('fullscreenchange',pressed);
   full.addEventListener('click',()=>{shut();(document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()).catch(()=>{})})}
  sharing.querySelector('[data-print]')?.addEventListener('click',()=>{shut();print()});
  syncX()}
 hide(document,el.dataset.replaces);host(null,document);   // the page itself is the view until a screen names one
 // ↔️ Only offer a shortcut to a rendered, overflowing scroll_html region of the current view.
 // The actual horizontal movement, arrows and keyboard controls remain owned by scroll.js.
 const more=el.querySelector('[data-menu="more"]'),jump=more?.querySelector('[data-scroll-region]');
 more?.addEventListener('toggle',()=>{if(more.open){adoptHelp();say(el)}});
 if(jump){
  const nearest=()=>{
   let best=null,distance=Infinity;
   for(const n of (view||document).querySelectorAll('[data-ui-scroll="row"],[data-ui-scroll="table"]')){
    if(el.contains(n)||n.closest('[hidden]')||!n.clientWidth||n.scrollWidth-n.clientWidth<=1||!n.getClientRects().length)continue;
    const win=n.ownerDocument.defaultView;
    if(win.getComputedStyle(n).visibility!=='visible')continue;
    const rect=n.getBoundingClientRect(),gap=Math.max(0,-rect.bottom,rect.top-win.innerHeight);
    if(gap<distance){best=n;distance=gap}
   }
   return best;
  };
  more.addEventListener('toggle',()=>{if(more.open)jump.hidden=!nearest()});
  jump.addEventListener('click',()=>{
   const target=nearest();
   if(!target){jump.hidden=true;return}
   shut();
   if(!target.hasAttribute('tabindex'))target.tabIndex=0;
   target.scrollIntoView({block:'nearest',inline:'nearest'});
   target.focus({preventScroll:true});
  });
 }
 sel?.addEventListener('change',()=>{setLang(sel.value);save({lang})});
 el.addEventListener('change',e=>{const c=e.target.closest('[data-chrome-choice]');if(c)send(c,{key:c.dataset.chromeChoice,value:c.value})});   // a choice of the page's own (a notation, a layout)
 let here,title,pend='';const key=a=>a.origin===location.origin?page(a.pathname)+a.hash:a.href,
  row=(href,text,mark='')=>{const li=document.createElement('li'),a=document.createElement('a'),arrow=document.createElement('span'),b=document.createElement('button');a.href=href;arrow.className='ui-world-arrow';arrow.setAttribute('aria-hidden','true');arrow.textContent=mark;a.append(arrow,text);b.type='button';b.className='ui-world-star';b.dataset.t='star';b.dataset.labelTarget=text;li.append(a,b);return li},
  spots=el.querySelector('.ui-world-spots'),favs=el.querySelector('.ui-world-favs');
 // 🗒️ is what shows: the page, or the view a screen says is open (ui-chrome-view) — its #name under the tab's title, then its contents,
 // the h2 to h4 of its own root, each level set in (a framed view keeps its sections to itself). A heading with no id gets
 // <view>-part-N (the page's: <chrome>-part-N). 🖼️ A frame it shows and may read (a preview; not a framed view's own app) adds its
 // h2 to h4 that have an id, in its place: such a row scrolls to its heading and has no ☆ (what a preview shows comes and goes).
 // 🗒️ reads again each time it opens.
 // A heading in a closed <details> (a nav's sections) opens it first.
 let shown=[];
 const reveal=h=>{for(let d=h?.closest('details:not([open])');d;d=d.parentElement.closest('details:not([open])'))d.open=true;return h};
 const place=(name,root)=>{shown=[name,root];for(const li of spots.querySelectorAll('[data-here]'))li.remove();
  const scope=!name||!root||root===document?document:root.ownerDocument===document?root:null,whole=scope===document;
  here=page(location.pathname)+(name?'#'+name:'');title=(document.title.trim()||here).slice(0,40);
  const heads=scope?[...scope.querySelectorAll(whole?'main :is(h2,h3,h4)':'h2,h3,h4')].filter(h=>!el.contains(h)&&h.textContent.trim()&&(h.tagName==='H2'||h.id&&h.dataset.part===undefined)&&(whole||h.getClientRects().length||h.closest('.ui-nav-section'))):[];   // a view's: those it shows; h3, h4 by the id the page gave them
  heads.forEach((h,i)=>{if(!h.id||h.dataset.part!==undefined){h.id=(name||el.id)+'-part-'+(i+1);h.dataset.part=''}});   // an id given here follows the view once it is named
  const framed=scope?[...scope.querySelectorAll(whole?'main iframe:not(.ui-view-frame)':'iframe:not(.ui-view-frame)')].flatMap(f=>{let d=null;try{d=f.contentDocument}catch{}
    return d&&f.getClientRects().length?[...d.querySelectorAll('h2[id],h3[id],h4[id]')].filter(h=>h.textContent.trim()&&(h.getClientRects().length||h.closest('.ui-nav-section'))).map(h=>[f,h]):[]}):[],
   all=heads.map(h=>[h,h]).concat(framed);
  if(framed.length)all.sort(([a],[b])=>a===b?0:a.compareDocumentPosition(b)&4?-1:1);   // stable: a frame's headings stay in their order
  const rows=[row(name?'#'+name:'#',title,'📍'),...all.map(([at,h])=>{const li=row(at===h?'#'+h.id:name?'#'+name:'#',h.textContent.trim().slice(0,40)),a=li.querySelector('a');
    li.dataset.level=h.tagName[1];a.setAttribute('translate','no');   // a section reads as its heading does, not as a catalogue word it happens to spell
    if(at===h){a.dataset.head=h.id;a.addEventListener('click',()=>reveal(document.getElementById(h.id)))}
    else{a.dataset.frameHead=h.id;li.querySelector('.ui-world-star').remove();
     a.addEventListener('click',e=>{e.preventDefault();reveal(at.contentDocument?.getElementById(h.id))?.scrollIntoView({block:'start',behavior:'instant'})})}
    return li})];
  for(const li of rows)li.dataset.here='';spots.prepend(...rows);rows[0].querySelector('a').setAttribute('aria-current','page')},
 // 🔖 #<view>-part-N from elsewhere (⭐, a link): the screen knows #<view>, so that opens first; the section is there once its view shows.
  part=name=>{if(pend&&name&&pend.startsWith(name+'-part-')){const at=document.getElementById(pend);if(at){history.replaceState(null,'','#'+pend);reveal(at).scrollIntoView()}pend='';return}
   let want='';try{want=decodeURIComponent(location.hash.slice(1))}catch{}
   const m=/^(.+)-part-\d+$/.exec(want),at=m&&document.getElementById(want);
   if(at)reveal(at).scrollIntoView();else if(m&&m[1]!==name&&m[1]!==el.id&&document.getElementById(m[1])){pend=want;location.replace('#'+m[1])}};
 place();
 const spotsMenu=spots.closest('details');spotsMenu?.querySelector('summary')?.addEventListener('click',()=>{if(!spotsMenu.open){place(...shown);show()}});   // read before it shows
 let fav=(Array.isArray(kept.fav)?kept.fav:[]).filter(f=>f&&typeof f.label==='string'&&typeof f.href==='string'&&/^(\/(?!\/)|https:\/\/)/.test(f.href));
 const removed=new Set(Array.isArray(kept.favRemoved)?kept.favRemoved:[]);
 // Let callers detect the explicit favorite removal event.
 el.dataset.favRemove='';
 const notifyRemoval=href=>document.dispatchEvent(new CustomEvent('ui-chrome-fav-remove',{detail:{id:el.id,href}}));
 const words=a=>a.lastChild.textContent,show=()=>{for(const a of spots.querySelectorAll('a')){const on=fav.some(f=>f.href===key(a)),b=a.parentElement.querySelector('.ui-world-star');if(b){b.setAttribute('aria-pressed',String(on));b.textContent=on?'★':'☆'}}
  const pin=el.querySelector('[data-pin-page]'),at=spots.querySelector('li[data-here] a');   // 📌 in ⋯ is the ☆ of the page that shows
  if(pin)pin.setAttribute('aria-pressed',String(!!at&&fav.some(f=>f.href===key(at))));
  favs.replaceChildren(...fav.slice(-32).map(f=>{const li=row(f.href,f.label.slice(0,80),f.href===here?'📍':''),b=li.querySelector('button');b.setAttribute('aria-pressed','true');b.textContent='★';return li}));say(el)};
 el.addEventListener('click',e=>{const b=e.target.closest('.ui-world-star'),s=e.target.closest('[data-scroll]');
  if(e.target.closest('[data-pin-page]'))spots.querySelector('li[data-here] .ui-world-star')?.click();
  if(b){const a=b.parentElement.querySelector('a'),k=key(a),item=fav.find(f=>f.href===k);
   if(item){
    fav=fav.filter(f=>f.href!==k);
    if(item.managed){removed.add(k);save({fav,favRemoved:[...removed]})}else save({fav});
    show();notifyRemoval(k);
   }else{fav=[...fav,{href:k,label:k===here?title:title+' › '+words(a)}];save({fav});show()}
  }
  if(s){shut();scrollTo({top:s.dataset.scroll==='top'?0:document.documentElement.scrollHeight,behavior:'smooth'})}
  const act=e.target.closest('[data-chrome-action]');
  if(act){e.preventDefault();
   if(act.hasAttribute('data-chrome-native'))send(act,{key:act.dataset.chromeAction,title:document.title,saved:new Date().toISOString()})
   else if(shownNow&&act.closest('[data-menu="save"]')){const key=act.dataset.chromeAction,requested=view;shownNow().then(shown=>{if(view===requested&&act.isConnected)send(act,{key,...shown})},()=>{if(view===requested&&act.isConnected)send(act,{key})})}
   else send(act,{key:act.dataset.chromeAction})}
  if(e.target.closest('.ui-world-rows a')||act||e.target.closest('[data-save]'))shut()});
 // ⭐ a page stars its own places too (a world's spots, a map's pins): ui-chrome-fav {href, label, on} adds (on true) or drops one,
 // kept as a section's is (a path on this site or https://; anything else is ignored), and ⭐ lists it.
 document.addEventListener('ui-chrome-fav',e=>{const d=e.detail||{},a=document.createElement('a');if(typeof d.href!=='string'||typeof d.label!=='string')return;
  const href=d.href.trim(),external=/^https:\/\//i.test(href);if(!external&&!/^(#|\/(?!\/))/.test(href))return;
  a.href=href;if(!external&&a.origin!==location.origin)return;
  const k=key(a);if(!/^(\/(?!\/)|https:\/\/)/.test(k))return;
  const item=fav.find(f=>f.href===k),managed=d.managed===true,label=d.label.slice(0,80);
  if(d.on){
   // A removal on another page is delivered when the owner next publishes this favorite.
   if(managed&&removed.has(k)){notifyRemoval(k);return}
   if(item){
    if((item.managed&&!managed)||((item.managed===true)===managed&&item.label===label))return;
    if(managed)item.managed=true;
    item.label=label;
   }else fav=[...fav,{href:k,label,...(managed?{managed:true}:{})}];
  }else{
   const acknowledged=managed&&removed.delete(k);
   if(!item&&!acknowledged)return;
   if(item)fav=fav.filter(f=>f.href!==k);
   if(acknowledged){save({fav,favRemoved:[...removed]});show();return}
  }
  save({fav});show()});
 activateHistory(view||document,el.hasAttribute('data-ui-view-loading'));
 show();setLang(CHROME_LANGS.includes(kept.lang)?kept.lang:CHROME_LANGS.includes(lang)?lang:'ja');part();
 // A lazy or framed view may arrive after setLang translated the document. Apply that same
 // validated language to the mounted root only, before reading its headings into the chrome.
 document.addEventListener('ui-chrome-view',e=>{const root=e.detail?.root;if(root!==document&&root?.querySelectorAll)say(root);place(e.detail?.name,root);show();part(e.detail?.name)});
 document.addEventListener('ui-view-loading',e=>{place(e.detail?.name,e.detail?.root);show()});
 document.dispatchEvent(new CustomEvent('ui-chrome-ready',{detail:{id:el.id}}));   // a screen that showed its view before this ran says it again
 const pause=el.querySelector('.ui-world-pause');pause?.addEventListener('click',()=>{const on=el.toggleAttribute('data-motion-paused');pause.setAttribute('aria-pressed',String(on));pause.textContent=on?pause.dataset.resume:pause.dataset.pause});
 // 💬 a chat among the emoji: ✖️ or Escape shuts it (on a phone a tap beside it too; from 960px it stays open while you work beside it,
 // and its own emoji or another menu shuts it). It says when it opens or shuts (ui-chrome-chat {open, box}), so the page that answers
 // can start what it needs then.
 const talk=el.querySelector('[data-menu=chat]');
 // It has an address, its box's id (#tools-chat): a link to it on this page opens it where you are, and a page opened at it starts with it open.
 if(talk){const box=talk.querySelector('[data-ui-chat]'),at=()=>{if(location.hash==='#'+box.id)talk.open=true};
  // Its emoji wears the first sign of the chat's status line (💤 ⏳ ✅ ⚠️): what the chat is doing shows while it is shut, too.
  const line=box.querySelector('[data-chat-status]'),sign=()=>{const text=line.textContent.trim(),
    first=text&&(Intl.Segmenter?[...new Intl.Segmenter().segment(text)][0].segment:[...text][0]);
   talk.firstElementChild.dataset.mark=/\p{Extended_Pictographic}/u.test(first)?first:''};
  new MutationObserver(sign).observe(line,{childList:true,characterData:true,subtree:true});sign();
  // It sits in the shared sheet (sheet_html's dialog; sheet.js keeps Tab in it and hears its backdrop): a modal sheet at the window's foot on a phone,
  // and wider than 960px a column shown beside the page (show(): the page stays yours). The <details> is what is open or shut: the sheet follows it, and tells it.
  const sheet=talk.querySelector('dialog'),wide=matchMedia('not all and (max-width:960px)'),lay=()=>{if(sheet.open)sheet.close();if(!talk.open)return;
   wide.matches?sheet.show():sheet.showModal();if(matchMedia('(pointer:fine)').matches)talk.querySelector('[data-chat-input]').focus()};
  sheet.addEventListener('close',()=>{if(!sheet.open)talk.open=false});wide.addEventListener('change',lay);
  talk.addEventListener('toggle',()=>{if(talk.open!==sheet.open)lay();document.dispatchEvent(new CustomEvent('ui-chrome-chat',{detail:{open:talk.open,box}}))});
  talk.querySelector('[data-chat-shut]').addEventListener('click',()=>{talk.open=false});
  document.addEventListener('click',e=>{const a=e.target.closest?.('a[href]');
   if(a&&a.hash==='#'+box.id&&a.origin===location.origin&&page(a.pathname)===page(location.pathname)){e.preventDefault();talk.open=true}});
  addEventListener('hashchange',at);at()}
 el.addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.isComposing)shut()});
 document.addEventListener('pointerdown',e=>{if(!el.contains(e.target))shut(commonPanel?.matches(':popover-open')?sharing:talk)});
 const board=el.querySelector('.ui-board');if(board)bindBoard(board);return el})}

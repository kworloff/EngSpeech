type Lang = 'ru' | 'uk' | 'be' | 'kk' | 'ro' | 'uz'

export const SUPPORTED_LANGS: string[] = ['ru', 'uk', 'be', 'kk', 'ro', 'uz']

export const TG_LANG_MAP: Record<string, string> = {
  ru: 'ru', uk: 'uk', be: 'be', kk: 'kk', ro: 'ro', uz: 'uz',
}

const strings = {
  // Nav
  'nav.home':        { ru: 'Главная', uk: 'Головна', be: 'Галоўная', kk: 'Басты', ro: 'Acasă', uz: 'Bosh' },
  'nav.courses':     { ru: 'Курсы', uk: 'Курси', be: 'Курсы', kk: 'Курстар', ro: 'Cursuri', uz: 'Kurslar' },
  'nav.chat':        { ru: 'Чат', uk: 'Чат', be: 'Чат', kk: 'Чат', ro: 'Chat', uz: 'Chat' },
  'nav.tools':       { ru: 'Инструменты', uk: 'Інструменти', be: 'Інструменты', kk: 'Құралдар', ro: 'Instrumente', uz: 'Vositalar' },
  'nav.progress':    { ru: 'Прогресс', uk: 'Прогрес', be: 'Прагрэс', kk: 'Прогресс', ro: 'Progres', uz: 'Jarayon' },
  'nav.more':        { ru: 'Ещё', uk: 'Ще', be: 'Яшчэ', kk: 'Тағы', ro: 'Mai mult', uz: 'Ko\'proq' },
  'nav.vocab':       { ru: 'Словарь', uk: 'Словник', be: 'Слоўнік', kk: 'Сөздік', ro: 'Vocabular', uz: "Lug'at" },
  'nav.games':       { ru: 'Игры', uk: 'Ігри', be: 'Гульні', kk: 'Ойындар', ro: 'Jocuri', uz: "O'yinlar" },

  // Daily page
  'daily.title':         { ru: 'Сегодня', uk: 'Сьогодні', be: 'Сёння', kk: 'Бүгін', ro: 'Astăzi', uz: 'Bugun' },
  'daily.flashcards':    { ru: 'Карточки', uk: 'Картки', be: 'Карткі', kk: 'Карточкалар', ro: 'Carduri', uz: 'Kartochkalar' },
  'daily.games':         { ru: 'Игры', uk: 'Ігри', be: 'Гульні', kk: 'Ойындар', ro: 'Jocuri', uz: 'O\'yinlar' },
  'daily.all_done':      { ru: 'Все задания выполнены! Возвращайся завтра.', uk: 'Усі завдання виконано! Повертайся завтра.', be: 'Усе заданні выкананы! Вяртайся заўтра.', kk: 'Барлық тапсырмалар орындалды! Ертең қайтыңыз.', ro: 'Toate sarcinile sunt finalizate! Revino mâine.', uz: 'Barcha vazifalar bajarildi! Ertaga qayting.' },
  'daily.streak':        { ru: 'дн.', uk: 'дн.', be: 'дн.', kk: 'күн', ro: 'zile', uz: 'kun' },
  'daily.task.word':     { ru: 'Слово дня', uk: 'Слово дня', be: 'Слова дня', kk: 'Күннің сөзі', ro: 'Cuvântul zilei', uz: 'Kunning so\'zi' },
  'daily.task.phrase':   { ru: 'Фраза дня', uk: 'Фраза дня', be: 'Фраза дня', kk: 'Күннің фразасы', ro: 'Fraza zilei', uz: 'Kunning iborasi' },
  'daily.task.quiz':     { ru: 'Квиз', uk: 'Квіз', be: 'Квіз', kk: 'Тест', ro: 'Quiz', uz: 'Quiz' },
  'daily.task.checkin':  { ru: 'Чек-ин', uk: 'Чек-ін', be: 'Чэк-ін', kk: 'Тексеру', ro: 'Check-in', uz: 'Tekshiruv' },
  'daily.quiz.questions': { ru: '5 вопросов · +15 XP', uk: '5 питань · +15 XP', be: '5 пытанняў · +15 XP', kk: '5 сұрақ · +15 XP', ro: '5 întrebări · +15 XP', uz: '5 savol · +15 XP' },
  'daily.checkin.xp':   { ru: '3 вопроса · +20 XP', uk: '3 питання · +20 XP', be: '3 пытанні · +20 XP', kk: '3 сұрақ · +20 XP', ro: '3 întrebări · +20 XP', uz: '3 savol · +20 XP' },
  'daily.back':          { ru: '← Назад', uk: '← Назад', be: '← Назад', kk: '← Артқа', ro: '← Înapoi', uz: '← Orqaga' },
  'daily.next':          { ru: 'Далее', uk: 'Далі', be: 'Далей', kk: 'Келесі', ro: 'Următor', uz: 'Keyingisi' },
  'daily.finish':        { ru: 'Завершить', uk: 'Завершити', be: 'Завяршыць', kk: 'Аяқтау', ro: 'Finalizare', uz: 'Tugatish' },
  'daily.submit':        { ru: 'Отправить', uk: 'Надіслати', be: 'Адправіць', kk: 'Жіберу', ro: 'Trimite', uz: 'Yuborish' },

  // Progress / settings
  'settings.title':      { ru: 'Настройки', uk: 'Налаштування', be: 'Налады', kk: 'Баптаулар', ro: 'Setări', uz: 'Sozlamalar' },
  'settings.profile':    { ru: 'Профиль', uk: 'Профіль', be: 'Профіль', kk: 'Профиль', ro: 'Profil', uz: 'Profil' },
  'settings.lang':       { ru: '🌍 Язык объяснений', uk: '🌍 Мова пояснень', be: '🌍 Мова тлумачэнняў', kk: '🌍 Түсіндіру тілі', ro: '🌍 Limba explicațiilor', uz: '🌍 Tushuntirish tili' },
  'settings.lang_hint':  { ru: 'Переводы, объяснения ошибок и подсказки — на этом языке', uk: 'Переклади, пояснення помилок і підказки — цією мовою', be: 'Пераклады, тлумачэнні памылак і падказкі — на гэтай мове', kk: 'Аудармалар, қателер түсіндірмелері — осы тілде', ro: 'Traducerile, explicațiile erorilor — în această limbă', uz: 'Tarjimalar, xato tushuntirishlari — shu tilda' },
  'settings.notify':     { ru: 'Напоминания от бота', uk: 'Нагадування від бота', be: 'Напаміны ад бота', kk: 'Боттан еске салулар', ro: 'Memento-uri de la bot', uz: 'Bot eslatmalari' },
  'settings.notify_sub': { ru: 'Ежедневные задания и стрик', uk: 'Щоденні завдання і стрік', be: 'Штодзённыя заданні і стрык', kk: 'Күнделікті тапсырмалар', ro: 'Sarcini zilnice și streak', uz: 'Kunlik vazifalar va streak' },
  'settings.checkin':    { ru: 'Тема чек-ина', uk: 'Тема чек-іну', be: 'Тэма чэк-іну', kk: 'Тексеру тақырыбы', ro: 'Tema check-in', uz: 'Tekshiruv mavzusi' },
  'settings.save':       { ru: 'Сохранить', uk: 'Зберегти', be: 'Захаваць', kk: 'Сақтау', ro: 'Salvează', uz: 'Saqlash' },
  'settings.saved':      { ru: '✓ Сохранено', uk: '✓ Збережено', be: '✓ Захавана', kk: '✓ Сақталды', ro: '✓ Salvat', uz: '✓ Saqlandi' },
  'settings.support':    { ru: 'Поддержка', uk: 'Підтримка', be: 'Падтрымка', kk: 'Қолдау', ro: 'Suport', uz: 'Yordam' },

  // Vocabulary
  'vocab.title':         { ru: 'Словарь', uk: 'Словник', be: 'Слоўнік', kk: 'Сөздік', ro: 'Vocabular', uz: "Lug'at" },
  'vocab.add':           { ru: '+ Добавить слово', uk: '+ Додати слово', be: '+ Дадаць слова', kk: '+ Сөз қосу', ro: '+ Adaugă cuvânt', uz: '+ So\'z qo\'shish' },
  'vocab.empty':         { ru: 'Словарь пуст — добавляй слова из чата', uk: 'Словник порожній — додавай слова з чату', be: 'Слоўнік пусты — дадавай словы з чату', kk: 'Сөздік бос — сөздерді чаттан қосыңыз', ro: 'Vocabularul e gol — adaugă cuvinte din chat', uz: "Lug'at bo'sh — chatdan so'z qo'shing" },
  'vocab.knew':          { ru: 'Знал', uk: 'Знав', be: 'Ведаў', kk: 'Білдім', ro: 'Știam', uz: 'Bildim' },
  'vocab.forgot':        { ru: 'Не знал', uk: 'Не знав', be: 'Не ведаў', kk: 'Білмедім', ro: 'Nu știam', uz: 'Bilmadim' },

  // Tools
  'tools.grammar':       { ru: '✍️ Грамматика', uk: '✍️ Граматика', be: '✍️ Граматыка', kk: '✍️ Грамматика', ro: '✍️ Gramatică', uz: '✍️ Grammatika' },
  'tools.improve':       { ru: '✨ Улучшить', uk: '✨ Покращити', be: '✨ Паляпшыць', kk: '✨ Жақсарту', ro: '✨ Îmbunătățire', uz: '✨ Yaxshilash' },
  'tools.photo':         { ru: '📸 Фото', uk: '📸 Фото', be: '📸 Фота', kk: '📸 Фото', ro: '📸 Foto', uz: '📸 Foto' },
  'tools.check':         { ru: 'Проверить', uk: 'Перевірити', be: 'Праверыць', kk: 'Тексеру', ro: 'Verifică', uz: 'Tekshirish' },
  'tools.checking':      { ru: 'Проверяю…', uk: 'Перевіряю…', be: 'Правяраю…', kk: 'Тексеруде…', ro: 'Verificând…', uz: 'Tekshirilmoqda…' },
  'tools.improve_btn':   { ru: 'Улучшить', uk: 'Покращити', be: 'Паляпшыць', kk: 'Жақсарту', ro: 'Îmbunătățire', uz: 'Yaxshilash' },
  'tools.improving':     { ru: 'Улучшаю…', uk: 'Покращую…', be: 'Паляпшаю…', kk: 'Жақсартуда…', ro: 'Îmbunătățind…', uz: 'Yaxshilanmoqda…' },
  'tools.no_errors':     { ru: '✅ Ошибок не найдено!', uk: '✅ Помилок не знайдено!', be: '✅ Памылак не знойдзена!', kk: '✅ Қателер табылмады!', ro: '✅ Fără erori!', uz: '✅ Xatolar topilmadi!' },
  'tools.corrected':     { ru: 'Исправленный текст', uk: 'Виправлений текст', be: 'Выпраўлены тэкст', kk: 'Түзетілген мәтін', ro: 'Text corectat', uz: 'Tuzatilgan matn' },
  'tools.changed':       { ru: 'Что изменилось', uk: 'Що змінилось', be: 'Што змянілася', kk: 'Не өзгерді', ro: 'Ce s-a schimbat', uz: 'Nima o\'zgardi' },
  'tools.copy':          { ru: 'Скопировать', uk: 'Скопіювати', be: 'Скапіяваць', kk: 'Көшіру', ro: 'Copiați', uz: 'Nusxa olish' },
  'tools.copied':        { ru: '✓ Скопировано', uk: '✓ Скопійовано', be: '✓ Скапіявана', kk: '✓ Көшірілді', ro: '✓ Copiat', uz: '✓ Nusxalandi' },
  'tools.photo_hint':    { ru: 'Пришли фото или скриншот — меню, вывеску, страницу книги — переведём текст и сохраним слова (JPEG, PNG, WEBP)', uk: 'Надішли фото або скриншот — меню, вивіску, сторінку книги — перекладемо текст і збережемо слова', be: 'Прышлі фота або скрыншот — меню, шыльду, старонку кнігі — пераклад тэкст', kk: 'Фото жіберіңіз — мәзір, белгі, кітап беті — мәтінді аударып, сөздерді сақтаймыз', ro: 'Trimite o fotografie — meniu, indicator, pagină de carte — traducem textul', uz: 'Rasm yuboring — menyu, belgi, kitob sahifasi — matnni tarjima qilamiz' },
  'tools.pick_photo':    { ru: 'Выбрать фото', uk: 'Вибрати фото', be: 'Выбраць фота', kk: 'Фото таңдау', ro: 'Alege fotografie', uz: 'Rasm tanlash' },
  'tools.other_photo':   { ru: '← Другое фото', uk: '← Інше фото', be: '← Іншае фота', kk: '← Басқа фото', ro: '← Altă fotografie', uz: '← Boshqa rasm' },
  'tools.analyzing':     { ru: 'Анализирую изображение…', uk: 'Аналізую зображення…', be: 'Аналізую выяву…', kk: 'Суретті талдауда…', ro: 'Analizând imaginea…', uz: 'Rasm tahlil qilinmoqda…' },
  'tools.no_text':       { ru: '😕 Текст на английском не найден', uk: '😕 Текст англійською не знайдено', be: '😕 Тэкст на ангельскай не знойдзены', kk: '😕 Ағылшынша мәтін табылмады', ro: '😕 Text în engleză negăsit', uz: '😕 Inglizcha matn topilmadi' },

  // Courses
  'courses.continue':    { ru: 'Продолжить', uk: 'Продовжити', be: 'Працягнуць', kk: 'Жалғастыру', ro: 'Continuă', uz: 'Davom etish' },
  'courses.start':       { ru: 'Начать', uk: 'Почати', be: 'Пачаць', kk: 'Бастау', ro: 'Începe', uz: 'Boshlash' },

  // Games
  'games.title':         { ru: 'Игры', uk: 'Ігри', be: 'Гульні', kk: 'Ойындар', ro: 'Jocuri', uz: "O'yinlar" },
  'games.coming_soon':   { ru: 'Скоро', uk: 'Незабаром', be: 'Хутка', kk: 'Жақында', ro: 'În curând', uz: 'Tez kunda' },
  'games.start':         { ru: 'Начать', uk: 'Почати', be: 'Пачаць', kk: 'Бастау', ro: 'Începe', uz: 'Boshlash' },
  'games.play_again':    { ru: 'Играть ещё', uk: 'Грати ще', be: 'Гуляць яшчэ', kk: 'Тағы ойнау', ro: 'Joacă din nou', uz: 'Yana o\'ynash' },
  'games.back':          { ru: '← Игры', uk: '← Ігри', be: '← Гульні', kk: '← Ойындар', ro: '← Jocuri', uz: "← O'yinlar" },

  'games.mf.level':      { ru: 'Ур.', uk: 'Рів.', be: 'Уз.', kk: 'Дең.', ro: 'Niv.', uz: 'Dar.' },
  'games.mf.finish':     { ru: '🏁 Финиш', uk: '🏁 Фініш', be: '🏁 Фініш', kk: '🏁 Финиш', ro: '🏁 Sosire', uz: '🏁 Finsh' },
  'games.mf.start_hint': { ru: 'Старт — выбери клетку нижнего ряда', uk: 'Старт — вибери клітинку нижнього ряду', be: 'Старт — выбяры клетку ніжняга рада', kk: 'Старт — төменгі қатардан ұяшық таңдаңыз', ro: 'Start — alege o celulă din rândul de jos', uz: 'Start — quyi qatordagi katakni tanlang' },
  'games.mf.steps':      { ru: 'Шагов:', uk: 'Кроків:', be: 'Крокаў:', kk: 'Қадам:', ro: 'Pași:', uz: 'Qadam:' },
  'games.mf.levelup':    { ru: '⚡ Уровень {n} — мин больше, время короче!', uk: '⚡ Рівень {n} — мін більше, часу менше!', be: '⚡ Узровень {n} — мін больш, часу менш!', kk: '⚡ Деңгей {n} — миналар көп, уақыт аз!', ro: '⚡ Nivelul {n} — mai multe mine, mai puțin timp!', uz: '⚡ Daraja {n} — minalar ko\'p, vaqt kam!' },
  'games.mf.reached':    { ru: '🏁 Дошёл до уровня {n}', uk: '🏁 Дійшов до рівня {n}', be: '🏁 Дайшоў да ўзроўню {n}', kk: '🏁 {n} деңгейіне жеттіңіз', ro: '🏁 Ai ajuns la nivelul {n}', uz: '🏁 {n}-darajaga yetdingiz' },
  'games.mf.died':       { ru: '💀 Подорвался на первом поле…', uk: '💀 Підірвався на першому полі…', be: '💀 Падарваўся на першым полі…', kk: '💀 Бірінші өрісте жарылды…', ro: '💀 Explodat pe primul câmp…', uz: '💀 Birinchi maydonda portladi…' },
  'games.mf.record':     { ru: 'Рекорд:', uk: 'Рекорд:', be: 'Рэкорд:', kk: 'Рекорд:', ro: 'Record:', uz: 'Rekord:' },
  'games.mf.title':      { ru: 'Минное поле', uk: 'Мінне поле', be: 'Мінавае поле', kk: 'Миналы өріс', ro: 'Câmpul minat', uz: 'Minali dala' },
  'games.mf.desc':       { ru: 'Пройди поле, не наступив на ложного друга переводчика', uk: 'Пройди поле, не наступивши на хибного друга перекладача', be: 'Прайдзі поле, не наступіўшы на хлуслівага сябра перакладчыка', kk: 'Жалған аудармашы досына баспай өтіңіз', ro: 'Traversează câmpul fără a călca pe traducătorul fals prieten', uz: 'Yolg\'on tarjimon do\'stiga qadam bosmasdan o\'ting' },
  'games.mf.intro':      { ru: 'Пройди с нижнего ряда до верхнего. Верный перевод — клетка безопасна. Неверный перевод — взрыв! Среди мин не только ложные друзья — проверяй каждое слово.', uk: 'Пройди знизу догори. Правильний переклад — клітинка безпечна. Невірний — вибух! Серед мін не лише хибні друзі — перевіряй кожне слово.', be: 'Прайдзі знізу ўверх. Правільны пераклад — клетка бяспечная. Няправільны — выбух! Сярод мін не толькі ілжывыя сябры — правярай кожнае слова.', kk: 'Төменнен жоғары өтіңіз. Дұрыс аударма — қауіпсіз ұяшық. Қате аударма — жарылыс! Миналар арасында тек жалған достар емес — әр сөзді тексеріңіз.', ro: 'Traversează de jos în sus. Traducere corectă — celulă sigură. Greșită — explozie! Printre mine nu sunt doar falși prieteni — verifică fiecare cuvânt.', uz: 'Pastdan yuqoriga o\'ting. To\'g\'ri tarjima — xavfsiz katak. Noto\'g\'ri — portlash! Minalar orasida faqat yolg\'on do\'stlar emas — har so\'zni tekshiring.' },
  'games.mf.rules':      { ru: '❤️ 3 жизни · 🔍 3 щупа · ⏱ 8 сек на ход', uk: '❤️ 3 життя · 🔍 3 зонди · ⏱ 8 сек на хід', be: '❤️ 3 жыцці · 🔍 3 зонды · ⏱ 8 сек на ход', kk: '❤️ 3 өмір · 🔍 3 зонд · ⏱ қадамға 8 сек', ro: '❤️ 3 vieți · 🔍 3 sonde · ⏱ 8 sec pe mutare', uz: '❤️ 3 hayot · 🔍 3 zond · ⏱ harakatga 8 sek' },
  'games.mf.xp_hint':   { ru: 'XP — за достижения: первое поле, 3 / 5 / 10 уровней и личные рекорды 🏆', uk: 'XP — за досягнення: перше поле, 3 / 5 / 10 рівнів і особисті рекорди 🏆', be: 'XP — за дасягненні: першае поле, 3 / 5 / 10 узроўняў і асабістыя рэкорды 🏆', kk: 'XP — жетістіктер үшін: бірінші өріс, 3 / 5 / 10 деңгей және жеке рекордтар 🏆', ro: 'XP — pentru realizări: primul câmp, 3 / 5 / 10 niveluri și recorduri personale 🏆', uz: 'XP — yutuqlar uchun: birinchi maydon, 3 / 5 / 10 daraja va shaxsiy rekordlar 🏆' },
  'games.mf.ai_gen':    { ru: 'AI генерирует поле под твой уровень…', uk: 'AI генерує поле під твій рівень…', be: 'AI генеруе поле пад твой узровень…', kk: 'AI деңгейіңізге арналған өріс жасауда…', ro: 'AI generează câmpul pentru nivelul tău…', uz: 'AI darajangizga mos maydon yaratmoqda…' },
  'games.mf.start':     { ru: 'Начать', uk: 'Почати', be: 'Пачаць', kk: 'Бастау', ro: 'Începe', uz: 'Boshlash' },

  'games.gp.title':      { ru: 'Граммар-патруль', uk: 'Граммар-патруль', be: 'Граммар-патруль', kk: 'Грамматика патрулі', ro: 'Patrula gramaticală', uz: 'Grammatika patrul' },
  'games.gp.desc':       { ru: 'Лови сообщения с ошибками в живом чате, пока не уехали', uk: 'Лови повідомлення з помилками в живому чаті, поки не поїхали', be: 'Лаві паведамленні з памылкамі ў жывым чаце, пакуль не з\'ехалі', kk: 'Кету алдында тірі чатта қателі хабарларды ұстаңыз', ro: 'Prinde mesajele cu greșeli din chat-ul live înainte să plece', uz: 'Jonli chatda xatoli xabarlarni jo\'nab ketishdan oldin ushlang' },

  'games.fl.title':      { ru: 'Перевёртыш', uk: 'Перевертень', be: 'Перавертыш', kk: 'Аудармашы', ro: 'Răsturnătorul', uz: 'Ag\'dargich' },
  'games.fl.desc':       { ru: 'Запомни фразу — потом собери из перемешанных слов', uk: 'Запам\'ятай фразу — потім збери з перемішаних слів', be: 'Запомні фразу — потым збяры з перамяшаных слоў', kk: 'Фразаны есте сақтаңыз — содан кейін аралас сөздерден жинаңыз', ro: 'Memorează fraza — apoi construiește din cuvinte amestecate', uz: 'Iborani eslab qoling — keyin aralash so\'zlardan yig\'ing' },
  'games.fl.intro':      { ru: 'Фраза мелькает — запомни! Потом собери её из перемешанных слов.\n\nЧем дальше — тем длиннее фраза, короче время запоминания и больше слов-ловушек которых не было в оригинале.\n\nXP за рекорды и серии без ошибок 🔥', uk: 'Фраза миготить — запам\'ятай! Потім збери її з перемішаних слів.\n\nЧим далі — тим довша фраза, коротший час запам\'ятовування і більше пасток.\n\nXP за рекорди та серії без помилок 🔥', be: 'Фраза мільгае — запомні! Потым збяры яе з перамяшаных слоў.\n\nЧым далей — тым даўжэй фраза, карацей час запамінання і болей слоў-пастак.\n\nXP за рэкорды і серыі без памылак 🔥', kk: 'Фраза жыпылықтайды — есте сақтаңыз! Содан кейін аралас сөздерден жинаңыз.\n\nӘрі қарай — ұзынырақ фраза, қысқа уақыт және көп тұзақ сөздер.\n\nXP рекордтар мен қателіксіз серия үшін 🔥', ro: 'Fraza apare — memorează! Apoi construiește-o din cuvinte amestecate.\n\nCu cât avansezi — cu atât mai lungă fraza, mai scurt timpul și mai multe capcane.\n\nXP pentru recorduri și serii fără greșeli 🔥', uz: 'Ibora bir lahza ko\'rinadi — eslab qoling! Keyin aralash so\'zlardan yig\'ing.\n\nQanchalik oldinga borsangiz — ibora uzunroq, vaqt qisqaroq va tuzoq so\'zlar ko\'proq.\n\nXP rekordlar va xatosiz seriyalar uchun 🔥' },
  'games.fl.start':      { ru: 'Начать', uk: 'Почати', be: 'Пачаць', kk: 'Бастау', ro: 'Începe', uz: 'Boshlash' },
  'games.fl.ai_gen':     { ru: 'AI подбирает фразы под твой уровень…', uk: 'AI підбирає фрази під твій рівень…', be: 'AI падбірае фразы пад твой узровень…', kk: 'AI деңгейіңізге фраза таңдауда…', ro: 'AI selectează fraze pentru nivelul tău…', uz: 'AI darajangizga iboralar tanlayapti…' },
  'games.fl.memorize':   { ru: 'Запомни фразу', uk: 'Запам\'ятай фразу', be: 'Запомні фразу', kk: 'Фразаны есте сақтаңыз', ro: 'Memorează fraza', uz: 'Iborani eslab qoling' },
  'games.fl.ready':      { ru: 'Готов →', uk: 'Готовий →', be: 'Гатовы →', kk: 'Дайынмын →', ro: 'Gata →', uz: 'Tayyor →' },
  'games.fl.tap_hint':   { ru: 'Тапай слова по порядку…', uk: 'Тапай слова по порядку…', be: 'Тапай словы па парадку…', kk: 'Сөздерді тәртіппен тапсыңыз…', ro: 'Apasă cuvintele în ordine…', uz: 'So\'zlarni tartib bilan toping…' },
  'games.fl.traps':      { ru: '⚠️ Среди тайлов {n} лишних слова', uk: '⚠️ Серед тайлів {n} зайвих слова', be: '⚠️ Сярод тайлаў {n} залішніх словы', kk: '⚠️ Тайлдар арасында {n} артық сөз', ro: '⚠️ Printre plăci {n} cuvinte în plus', uz: '⚠️ Taylllar orasida {n} ta ortiqcha so\'z' },
  'games.fl.phrase':     { ru: 'Фраза {n} / {total}', uk: 'Фраза {n} / {total}', be: 'Фраза {n} / {total}', kk: 'Фраза {n} / {total}', ro: 'Fraza {n} / {total}', uz: 'Ibora {n} / {total}' },
  'games.fl.solved':     { ru: 'Собрано: {n}', uk: 'Зібрано: {n}', be: 'Сабрана: {n}', kk: 'Жиналды: {n}', ro: 'Colectat: {n}', uz: 'Yig\'ildi: {n}' },
  'games.fl.next':       { ru: 'Следующая →', uk: 'Наступна →', be: 'Наступная →', kk: 'Келесі →', ro: 'Următoarea →', uz: 'Keyingisi →' },
  'games.fl.finish':     { ru: 'Завершить', uk: 'Завершити', be: 'Завяршыць', kk: 'Аяқтау', ro: 'Finalizează', uz: 'Tugatish' },
  'games.fl.saving':     { ru: 'Сохраняю результат…', uk: 'Зберігаю результат…', be: 'Захоўваю вынік…', kk: 'Нәтижені сақтауда…', ro: 'Salvez rezultatul…', uz: 'Natijani saqlamoqdaman…' },
  'games.fl.again':      { ru: 'Ещё раз', uk: 'Ще раз', be: 'Яшчэ раз', kk: 'Тағы бір рет', ro: 'Încă o dată', uz: 'Yana bir bor' },
  'games.fl.end.done':   { ru: '🏁 Все фразы пройдены!', uk: '🏁 Всі фрази пройдені!', be: '🏁 Усе фразы пройдзены!', kk: '🏁 Барлық фразалар аяқталды!', ro: '🏁 Toate frazele parcurse!', uz: '🏁 Barcha iboralar tugadi!' },
  'games.fl.end.lives':  { ru: '💀 Жизни закончились', uk: '💀 Життя закінчились', be: '💀 Жыцці скончыліся', kk: '💀 Өмірлер таусылды', ro: '💀 Vieți terminate', uz: '💀 Hayotlar tugadi' },
  'games.fl.end.time':   { ru: '⏱ Время вышло — игра окончена', uk: '⏱ Час вийшов — гра закінчена', be: '⏱ Час вышаў — гульня скончана', kk: '⏱ Уақыт бітті — ойын аяқталды', ro: '⏱ Timp expirat — joc terminat', uz: '⏱ Vaqt tugadi — o\'yin tugadi' },
  'games.fl.stats':      { ru: 'Собрал: {solved} / {total} фраз', uk: 'Зібрав: {solved} / {total} фраз', be: 'Сабраў: {solved} / {total} фраз', kk: 'Жинады: {solved} / {total} фраза', ro: 'Colectat: {solved} / {total} fraze', uz: 'Yig\'ildi: {solved} / {total} ibora' },
  'games.fl.record':     { ru: 'Рекорд: {n}', uk: 'Рекорд: {n}', be: 'Рэкорд: {n}', kk: 'Рекорд: {n}', ro: 'Record: {n}', uz: 'Rekord: {n}' },
  'games.fl.verdict.ok': { ru: '✅ Собрал!', uk: '✅ Зібрав!', be: '✅ Сабраў!', kk: '✅ Жинады!', ro: '✅ Colectat!', uz: '✅ Yig\'ildi!' },
  'games.fl.verdict.perfect': { ru: '🔥 Без ошибок!', uk: '🔥 Без помилок!', be: '🔥 Без памылак!', kk: '🔥 Қателіксіз!', ro: '🔥 Fără greșeli!', uz: '🔥 Xatosiz!' },
  'games.fl.verdict.timeout': { ru: '⏱ Не успел −❤️', uk: '⏱ Не встиг −❤️', be: '⏱ Не паспеў −❤️', kk: '⏱ Үлгермеді −❤️', ro: '⏱ Nu ai reușit −❤️', uz: '⏱ Ulgurмadi −❤️' },
  'games.fl.verdict.miss': { ru: '❌ Ошибка −❤️', uk: '❌ Помилка −❤️', be: '❌ Памылка −❤️', kk: '❌ Қате −❤️', ro: '❌ Greșeală −❤️', uz: '❌ Xato −❤️' },
  'games.fl.words':      { ru: '{n} слов', uk: '{n} слів', be: '{n} слоў', kk: '{n} сөз', ro: '{n} cuvinte', uz: '{n} ta so\'z' },
  'games.fl.traps_count': { ru: '+ {n} ловушк', uk: '+ {n} пастк', be: '+ {n} пастк', kk: '+ {n} тұзақ', ro: '+ {n} capcane', uz: '+ {n} ta tuzoq' },
  'games.fl.translation': { ru: 'Перевод:', uk: 'Переклад:', be: 'Пераклад:', kk: 'Аударма:', ro: 'Traducere:', uz: 'Tarjima:' },

  'games.soon.1':        { ru: '🕵️ Контрабанда — поймай слово-самозванца', uk: '🕵️ Контрабанда — впіймай слово-самозванця', be: '🕵️ Кантрабанда — злаві слова-самазванца', kk: '🕵️ Контрабанда — жалған сөзді ұстаңыз', ro: '🕵️ Contrabandă — prinde cuvântul impostор', uz: '🕵️ Kontrabanda — yolg\'onchi so\'zni ushlang' },
  'games.soon.2':        { ru: '🧩 Эмодзи-шифр — угадай идиому по ребусу', uk: '🧩 Емодзі-шифр — вгадай ідіому за ребусом', be: '🧩 Эмодзі-шыфр — угадай ідыёму па рэбусе', kk: '🧩 Эмодзи-шифр — ребустан идиоманы тапыңыз', ro: '🧩 Cifrul emoji — ghicește idioma din rebus', uz: '🧩 Emoji-shifrа — rebusdan idiomani toping' },
  'games.soon.3':        { ru: '💬 Час пик — small talk на выживание', uk: '💬 Година пік — small talk на виживання', be: '💬 Гадзіна пік — small talk на выжыванне', kk: '💬 Пик сағаты — тіршілік үшін small talk', ro: '💬 Ora de vârf — small talk pe supraviețuire', uz: '💬 Cho\'qqi soati — omon qolish uchun small talk' },

  // Vocabulary extra
  'vocab.review':        { ru: 'Повторение', uk: 'Повторення', be: 'Паўтарэнне', kk: 'Қайталау', ro: 'Repetare', uz: 'Takrorlash' },
  'vocab.all':           { ru: 'Все слова', uk: 'Усі слова', be: 'Усе словы', kk: 'Барлық сөздер', ro: 'Toate cuvintele', uz: 'Barcha so\'zlar' },
  'vocab.done_title':    { ru: 'Все карточки пройдены!', uk: 'Усі картки пройдено!', be: 'Усе карткі пройдзены!', kk: 'Барлық карточкалар өтілді!', ro: 'Toate cardurile parcurse!', uz: 'Barcha kartochkalar tugadi!' },
  'vocab.done_sub':      { ru: 'Возвращайся завтра — новые слова уже ждут.', uk: 'Повертайся завтра — нові слова вже чекають.', be: 'Вяртайся заўтра — новыя словы ўжо чакаюць.', kk: 'Ертең қайтыңыз — жаңа сөздер күтіп тұр.', ro: 'Revino mâine — cuvinte noi te așteaptă.', uz: 'Ertaga qayting — yangi so\'zlar kutmoqda.' },
  'vocab.to_review':     { ru: 'к повторению', uk: 'до повторення', be: 'да паўтарэння', kk: 'қайталауға', ro: 'de repetat', uz: 'takrorlashga' },
  'vocab.flip_hint':     { ru: 'нажми чтобы перевернуть', uk: 'натисни щоб перевернути', be: 'націсні каб перавярнуць', kk: 'аудару үшін басыңыз', ro: 'apasă pentru a întoarce', uz: 'aylantirish uchun bosing' },

  // Progress
  'progress.streak':     { ru: 'дней стрик', uk: 'днів стрік', be: 'дзён стрык', kk: 'күн стрик', ro: 'zile streak', uz: 'kun streak' },
  'progress.words':      { ru: 'слов', uk: 'слів', be: 'слоў', kk: 'сөз', ro: 'cuvinte', uz: 'so\'z' },
  'progress.xp_week':    { ru: 'XP за 7 дней', uk: 'XP за 7 днів', be: 'XP за 7 дзён', kk: '7 күндегі XP', ro: 'XP în 7 zile', uz: '7 kunlik XP' },
  'progress.weak':       { ru: 'Слабые темы', uk: 'Слабкі теми', be: 'Слабыя тэмы', kk: 'Әлсіз тақырыптар', ro: 'Teme slabe', uz: 'Kuchsiz mavzular' },
  'progress.try_pro':    { ru: '🚀 Попробуй Pro — безлимит + голос', uk: '🚀 Спробуй Pro — безліміт + голос', be: '🚀 Паспрабуй Pro — безліміт + голас', kk: '🚀 Pro байқап көріңіз — лимитсіз + дауыс', ro: '🚀 Încearcă Pro — nelimitat + voce', uz: '🚀 Pro sinab ko\'ring — cheksiz + ovoz' },
  'progress.plans_ref':  { ru: '💎 Тарифы и реферальная программа', uk: '💎 Тарифи і реферальна програма', be: '💎 Тарыфы і рэферальная праграма', kk: '💎 Тарифтер мен рефералдық бағдарлама', ro: '💎 Planuri și program de recomandare', uz: '💎 Tariflar va referal dasturi' },

  // Courses extra
  'courses.lesson':      { ru: 'Урок', uk: 'Урок', be: 'Урок', kk: 'Сабақ', ro: 'Lecția', uz: 'Dars' },
  'courses.lessons':     { ru: 'уроков', uk: 'уроків', be: 'урокаў', kk: 'сабақ', ro: 'lecții', uz: 'dars' },
  'courses.count':       { ru: 'курсов', uk: 'курсів', be: 'курсаў', kk: 'курс', ro: 'cursuri', uz: 'kurs' },
  'courses.theory':      { ru: 'Теория', uk: 'Теорія', be: 'Тэорыя', kk: 'Теория', ro: 'Teorie', uz: 'Nazariya' },
  'courses.examples':    { ru: 'Примеры', uk: 'Приклади', be: 'Прыклады', kk: 'Мысалдар', ro: 'Exemple', uz: 'Misollar' },
  'courses.start_ex':    { ru: 'Начать упражнения', uk: 'Почати вправи', be: 'Пачаць практыкаванні', kk: 'Жаттығуларды бастау', ro: 'Începe exercițiile', uz: 'Mashqlarni boshlash' },
  'courses.final_quiz':  { ru: 'Финальный квиз', uk: 'Фінальний квіз', be: 'Фінальны квіз', kk: 'Қорытынды тест', ro: 'Quiz final', uz: 'Yakuniy quiz' },
  'courses.retry':       { ru: 'Пройти ещё раз', uk: 'Пройти ще раз', be: 'Прайсці яшчэ раз', kk: 'Қайта өту', ro: 'Încearcă din nou', uz: 'Qayta o\'tish' },
  'courses.start_quiz':  { ru: 'Начать квиз →', uk: 'Почати квіз →', be: 'Пачаць квіз →', kk: 'Тестті бастау →', ro: 'Începe quiz →', uz: 'Quizni boshlash →' },
  'courses.to_course':   { ru: 'К курсу', uk: 'До курсу', be: 'Да курса', kk: 'Курсқа', ro: 'La curs', uz: 'Kursga' },
  'courses.to_sections': { ru: 'К разделам', uk: 'До розділів', be: 'Да раздзелаў', kk: 'Бөлімдерге', ro: 'La secțiuni', uz: 'Bo\'limlarga' },
  'courses.passed':      { ru: 'Отлично! Урок пройден.', uk: 'Чудово! Урок пройдено.', be: 'Выдатна! Урок пройдзены.', kk: 'Тамаша! Сабақ өтілді.', ro: 'Excelent! Lecție finalizată.', uz: 'Ajoyib! Dars tugadi.' },
  'courses.failed':      { ru: 'Попробуй ещё раз — нужно 70%+', uk: 'Спробуй ще раз — потрібно 70%+', be: 'Паспрабуй яшчэ раз — трэба 70%+', kk: 'Қайталап көріңіз — 70%+ керек', ro: 'Încearcă din nou — necesar 70%+', uz: 'Qayta urinib ko\'ring — 70%+ kerak' },
  'courses.done':        { ru: 'Курс завершён! Молодец!', uk: 'Курс завершено! Молодець!', be: 'Курс завершаны! Малайчына!', kk: 'Курс аяқталды! Жарайсыз!', ro: 'Curs finalizat! Bravo!', uz: 'Kurs tugadi! Barakalla!' },
  'courses.question':    { ru: 'Вопрос', uk: 'Питання', be: 'Пытанне', kk: 'Сұрақ', ro: 'Întrebarea', uz: 'Savol' },
  'courses.ex_choice':   { ru: 'Выбери правильный вариант', uk: 'Вибери правильний варіант', be: 'Выберы правільны варыянт', kk: 'Дұрыс нұсқаны таңдаңыз', ro: 'Alege varianta corectă', uz: 'To\'g\'ri variantni tanlang' },
  'courses.ex_fill':     { ru: 'Заполни пропуск', uk: 'Заповни пропуск', be: 'Запоўні пропуск', kk: 'Бос орынды толтырыңыз', ro: 'Completează spațiul', uz: 'Bo\'sh joyni to\'ldiring' },
  'courses.ex_translate':{ ru: 'Переведи на английский', uk: 'Переклади англійською', be: 'Перакладзі на ангельскую', kk: 'Ағылшыншаға аударыңыз', ro: 'Tradu în engleză', uz: 'Inglizchaga tarjima qiling' },
  'courses.correct':     { ru: '✓ Верно!', uk: '✓ Правильно!', be: '✓ Правільна!', kk: '✓ Дұрыс!', ro: '✓ Corect!', uz: '✓ To\'g\'ri!' },
  'courses.correct_is':  { ru: '✗ Правильно:', uk: '✗ Правильно:', be: '✗ Правільна:', kk: '✗ Дұрысы:', ro: '✗ Corect:', uz: '✗ To\'g\'risi:' },
  'courses.fill_ph':     { ru: 'Введи слово...', uk: 'Введи слово...', be: 'Увядзі слова...', kk: 'Сөзді енгізіңіз...', ro: 'Introdu cuvântul...', uz: 'So\'zni kiriting...' },
  'courses.translate_ph':{ ru: 'Переведи...', uk: 'Переклади...', be: 'Перакладзі...', kk: 'Аударыңыз...', ro: 'Tradu...', uz: 'Tarjima qiling...' },
  'courses.lesson_err':  { ru: 'Не удалось загрузить урок. Попробуй ещё раз.', uk: 'Не вдалося завантажити урок. Спробуй ще раз.', be: 'Не атрымалася загрузіць урок. Паспрабуй яшчэ раз.', kk: 'Сабақты жүктеу мүмкін болмады. Қайталап көріңіз.', ro: 'Lecția nu a putut fi încărcată. Încearcă din nou.', uz: 'Darsni yuklab bo\'lmadi. Qayta urinib ko\'ring.' },
  'courses.quiz_err':    { ru: 'Не удалось загрузить квиз. Попробуй ещё раз.', uk: 'Не вдалося завантажити квіз. Спробуй ще раз.', be: 'Не атрымалася загрузіць квіз. Паспрабуй яшчэ раз.', kk: 'Тестті жүктеу мүмкін болмады. Қайталап көріңіз.', ro: 'Quiz-ul nu a putut fi încărcat. Încearcă din nou.', uz: 'Quizni yuklab bo\'lmadi. Qayta urinib ko\'ring.' },
  'courses.check':       { ru: 'Проверить', uk: 'Перевірити', be: 'Праверыць', kk: 'Тексеру', ro: 'Verifică', uz: 'Tekshirish' },

  // Plans
  'plans.your':          { ru: 'Твой план', uk: 'Твій план', be: 'Твой план', kk: 'Сіздің жоспарыңыз', ro: 'Planul tău', uz: 'Sizning rejangiz' },
  'plans.until':         { ru: 'до', uk: 'до', be: 'да', kk: 'дейін', ro: 'până la', uz: 'gacha' },
  'plans.free':          { ru: 'Бесплатный', uk: 'Безкоштовний', be: 'Бясплатны', kk: 'Тегін', ro: 'Gratuit', uz: 'Bepul' },
  'plans.why':           { ru: 'Почему EngSpeech?', uk: 'Чому EngSpeech?', be: 'Чаму EngSpeech?', kk: 'Неге EngSpeech?', ro: 'De ce EngSpeech?', uz: 'Nega EngSpeech?' },
  'plans.popular':       { ru: 'Популярный', uk: 'Популярний', be: 'Папулярны', kk: 'Танымал', ro: 'Popular', uz: 'Mashhur' },
  'plans.current':       { ru: 'Текущий план', uk: 'Поточний план', be: 'Бягучы план', kk: 'Ағымдағы жоспар', ro: 'Plan curent', uz: 'Joriy reja' },
  'plans.buy_for':       { ru: 'Купить за', uk: 'Купити за', be: 'Купіць за', kk: 'Сатып алу:', ro: 'Cumpără cu', uz: 'Sotib olish:' },
  'plans.paid':          { ru: '✓ Оплата прошла! Подписка активирована.', uk: '✓ Оплата пройшла! Підписку активовано.', be: '✓ Аплата прайшла! Падпіска актываваная.', kk: '✓ Төлем өтті! Жазылым іске қосылды.', ro: '✓ Plată reușită! Abonament activat.', uz: '✓ To\'lov o\'tdi! Obuna faollashtirildi.' },
  'plans.pay_err':       { ru: 'Ошибка оплаты. Попробуй ещё раз.', uk: 'Помилка оплати. Спробуй ще раз.', be: 'Памылка аплаты. Паспрабуй яшчэ раз.', kk: 'Төлем қатесі. Қайталап көріңіз.', ro: 'Eroare de plată. Încearcă din nou.', uz: 'To\'lov xatosi. Qayta urinib ko\'ring.' },
  'plans.invoice_err':   { ru: 'Не удалось создать счёт. Попробуй позже.', uk: 'Не вдалося створити рахунок. Спробуй пізніше.', be: 'Не атрымалася стварыць рахунак. Паспрабуй пазней.', kk: 'Шот жасау мүмкін болмады. Кейінірек көріңіз.', ro: 'Factura nu a putut fi creată. Încearcă mai târziu.', uz: 'Hisob yaratib bo\'lmadi. Keyinroq urinib ko\'ring.' },
  'plans.link_copied':   { ru: 'Ссылка скопирована!', uk: 'Посилання скопійовано!', be: 'Спасылка скапіяваная!', kk: 'Сілтеме көшірілді!', ro: 'Link copiat!', uz: 'Havola nusxalandi!' },
  'plans.ref_title':     { ru: 'Пригласи друга — получи бонус', uk: 'Запроси друга — отримай бонус', be: 'Запрасі сябра — атрымай бонус', kk: 'Досыңызды шақырыңыз — бонус алыңыз', ro: 'Invită un prieten — primește bonus', uz: 'Do\'stingizni taklif qiling — bonus oling' },
  'plans.invited':       { ru: 'приглашено', uk: 'запрошено', be: 'запрошана', kk: 'шақырылды', ro: 'invitați', uz: 'taklif qilindi' },
  'plans.active':        { ru: 'активных', uk: 'активних', be: 'актыўных', kk: 'белсенді', ro: 'activi', uz: 'faol' },
  'plans.days_got':      { ru: 'дней получено', uk: 'днів отримано', be: 'дзён атрымана', kk: 'күн алынды', ro: 'zile primite', uz: 'kun olindi' },
  'plans.share':         { ru: 'Поделиться', uk: 'Поділитися', be: 'Падзяліцца', kk: 'Бөлісу', ro: 'Distribuie', uz: 'Ulashish' },

  // Chat
  'chat.free':           { ru: 'Свободный чат', uk: 'Вільний чат', be: 'Свабодны чат', kk: 'Еркін чат', ro: 'Chat liber', uz: 'Erkin chat' },
  'chat.free_desc':      { ru: 'Говори на любые темы, бот исправляет и помогает', uk: 'Говори на будь-які теми, бот виправляє і допомагає', be: 'Размаўляй на любыя тэмы, бот выпраўляе і дапамагае', kk: 'Кез келген тақырыпта сөйлесіңіз, бот түзетеді', ro: 'Vorbește despre orice, botul corectează și ajută', uz: 'Istalgan mavzuda gapiring, bot to\'g\'rilaydi' },
  'chat.pick_mode':      { ru: 'Выбери режим', uk: 'Вибери режим', be: 'Выберы рэжым', kk: 'Режимді таңдаңыз', ro: 'Alege modul', uz: 'Rejimni tanlang' },
  'chat.pick_track':     { ru: 'Выбери трек интервью', uk: 'Вибери трек інтерв\'ю', be: 'Выберы трэк інтэрв\'ю', kk: 'Сұхбат тректі таңдаңыз', ro: 'Alege track-ul de interviu', uz: 'Intervyu trekini tanlang' },
  'chat.interview':      { ru: 'Интервью', uk: 'Інтерв\'ю', be: 'Інтэрв\'ю', kk: 'Сұхбат', ro: 'Interviu', uz: 'Intervyu' },
  'chat.start_title':    { ru: 'Начни разговор', uk: 'Почни розмову', be: 'Пачні размову', kk: 'Сөйлесуді бастаңыз', ro: 'Începe conversația', uz: 'Suhbatni boshlang' },
  'chat.start_hint':     { ru: 'Пиши по-английски — бот исправит ошибки и поможет говорить лучше', uk: 'Пиши англійською — бот виправить помилки і допоможе говорити краще', be: 'Пішы па-ангельску — бот выправіць памылкі і дапаможа', kk: 'Ағылшынша жазыңыз — бот қателерді түзетеді', ro: 'Scrie în engleză — botul corectează greșelile', uz: 'Inglizcha yozing — bot xatolarni to\'g\'rilaydi' },
  'chat.interview_hint': { ru: 'Нажми ⌄ в шапке → Mock Interview → выбери трек', uk: 'Натисни ⌄ у шапці → Mock Interview → вибери трек', be: 'Націсні ⌄ у шапцы → Mock Interview → выберы трэк', kk: 'Жоғарыдағы ⌄ басыңыз → Mock Interview → трек таңдаңыз', ro: 'Apasă ⌄ sus → Mock Interview → alege track', uz: 'Yuqorida ⌄ bosing → Mock Interview → trek tanlang' },
  'chat.show_tr':        { ru: '🇷🇺 Показать перевод', uk: '🇺🇦 Показати переклад', be: '🇧🇾 Паказаць пераклад', kk: '🇰🇿 Аударманы көрсету', ro: '🇲🇩 Arată traducerea', uz: '🇺🇿 Tarjimani ko\'rsatish' },
  'chat.conn_err':       { ru: 'Ошибка соединения', uk: 'Помилка з\'єднання', be: 'Памылка злучэння', kk: 'Байланыс қатесі', ro: 'Eroare de conexiune', uz: 'Ulanish xatosi' },
  'chat.interview_done': { ru: '🏆 Интервью завершено!', uk: '🏆 Інтерв\'ю завершено!', be: '🏆 Інтэрв\'ю завершана!', kk: '🏆 Сұхбат аяқталды!', ro: '🏆 Interviu finalizat!', uz: '🏆 Intervyu tugadi!' },
  'chat.interview_err':  { ru: 'Не удалось начать интервью', uk: 'Не вдалося почати інтерв\'ю', be: 'Не атрымалася пачаць інтэрв\'ю', kk: 'Сұхбатты бастау мүмкін болмады', ro: 'Interviul nu a putut începe', uz: 'Intervyuni boshlab bo\'lmadi' },
  'chat.repeat':         { ru: 'Повтори за диктором', uk: 'Повтори за диктором', be: 'Паўтары за дыктарам', kk: 'Диктордан кейін қайталаңыз', ro: 'Repetă după vorbitor', uz: 'Diktordan keyin takrorlang' },
  'chat.listen':         { ru: '▶ Послушать', uk: '▶ Послухати', be: '▶ Паслухаць', kk: '▶ Тыңдау', ro: '▶ Ascultă', uz: '▶ Tinglash' },
  'chat.playing':        { ru: '🔊 Играет…', uk: '🔊 Грає…', be: '🔊 Грае…', kk: '🔊 Ойнауда…', ro: '🔊 Se redă…', uz: '🔊 Ijro etilmoqda…' },
  'chat.next_phrase':    { ru: 'Следующая фраза →', uk: 'Наступна фраза →', be: 'Наступная фраза →', kk: 'Келесі фраза →', ro: 'Fraza următoare →', uz: 'Keyingi ibora →' },
  'chat.mic_hint':       { ru: 'Нажми 🎤 — повтори фразу голосом', uk: 'Натисни 🎤 — повтори фразу голосом', be: 'Націсні 🎤 — паўтары фразу голасам', kk: '🎤 басыңыз — фразаны дауыспен қайталаңыз', ro: 'Apasă 🎤 — repetă fraza cu vocea', uz: '🎤 bosing — iborani ovoz bilan takrorlang' },
  'chat.phrase_loading': { ru: 'Загрузка фразы…', uk: 'Завантаження фрази…', be: 'Загрузка фразы…', kk: 'Фраза жүктелуде…', ro: 'Se încarcă fraza…', uz: 'Ibora yuklanmoqda…' },
  'chat.phrase_err':     { ru: 'Ошибка загрузки фразы', uk: 'Помилка завантаження фрази', be: 'Памылка загрузкі фразы', kk: 'Фразаны жүктеу қатесі', ro: 'Eroare la încărcarea frazei', uz: 'Iborani yuklash xatosi' },
  'chat.missed':         { ru: 'пропущено', uk: 'пропущено', be: 'прапушчана', kk: 'өткізілді', ro: 'omis', uz: 'tashlab ketildi' },
  'chat.no_mic':         { ru: 'Нет доступа к микрофону', uk: 'Немає доступу до мікрофона', be: 'Няма доступу да мікрафона', kk: 'Микрофонға қол жеткізу жоқ', ro: 'Fără acces la microfon', uz: 'Mikrofonga ruxsat yo\'q' },
  'chat.no_speech':      { ru: 'Не удалось распознать речь', uk: 'Не вдалося розпізнати мовлення', be: 'Не атрымалася распазнаць маўленне', kk: 'Сөйлеуді тану мүмкін болмады', ro: 'Vorbirea nu a putut fi recunoscută', uz: 'Nutqni aniqlab bo\'lmadi' },
  'chat.recording':      { ru: 'Запись…', uk: 'Запис…', be: 'Запіс…', kk: 'Жазылуда…', ro: 'Înregistrare…', uz: 'Yozilmoqda…' },
  'chat.new':            { ru: 'Новый чат', uk: 'Новий чат', be: 'Новы чат', kk: 'Жаңа чат', ro: 'Chat nou', uz: 'Yangi chat' },
  'chat.mock_desc':      { ru: '5 вопросов, разбор каждого ответа, итоговый скор', uk: '5 питань, розбір кожної відповіді, підсумковий скор', be: '5 пытанняў, разбор кожнага адказу, выніковы скор', kk: '5 сұрақ, әр жауапты талдау, қорытынды балл', ro: '5 întrebări, analiza fiecărui răspuns, scor final', uz: '5 savol, har bir javob tahlili, yakuniy ball' },
  'chat.shadow_desc':    { ru: 'Слушай фразу — повторяй голосом — получай оценку', uk: 'Слухай фразу — повторюй голосом — отримуй оцінку', be: 'Слухай фразу — паўтарай голасам — атрымлівай адзнаку', kk: 'Фразаны тыңдаңыз — дауыспен қайталаңыз — баға алыңыз', ro: 'Ascultă fraza — repetă cu vocea — primește notă', uz: 'Iborani tinglang — ovoz bilan takrorlang — baho oling' },

  // Settings extra
  'settings.name':       { ru: 'Имя', uk: 'Ім\'я', be: 'Імя', kk: 'Аты', ro: 'Nume', uz: 'Ism' },
  'settings.level':      { ru: 'Уровень', uk: 'Рівень', be: 'Узровень', kk: 'Деңгей', ro: 'Nivel', uz: 'Daraja' },
  'settings.plan':       { ru: 'Тариф', uk: 'Тариф', be: 'Тарыф', kk: 'Тариф', ro: 'Plan', uz: 'Tarif' },
  'settings.since':      { ru: 'В приложении с', uk: 'У застосунку з', be: 'У дадатку з', kk: 'Қосымшада:', ro: 'În aplicație din', uz: 'Ilovada:' },
  'settings.checkin_hint': { ru: 'Вопросы будут на эту тему — Work meetings, Travel, Technology…', uk: 'Питання будуть на цю тему — Work meetings, Travel, Technology…', be: 'Пытанні будуць на гэтую тэму — Work meetings, Travel, Technology…', kk: 'Сұрақтар осы тақырыпта болады — Work meetings, Travel…', ro: 'Întrebările vor fi pe această temă — Work meetings, Travel…', uz: 'Savollar shu mavzuda bo\'ladi — Work meetings, Travel…' },
  'settings.bot':        { ru: 'Бот', uk: 'Бот', be: 'Бот', kk: 'Бот', ro: 'Bot', uz: 'Bot' },

  // Generic
  'loading':             { ru: 'Загрузка...', uk: 'Завантаження...', be: 'Загрузка...', kk: 'Жүктелуде...', ro: 'Se încarcă...', uz: 'Yuklanmoqda...' },
  'error':               { ru: 'Ошибка. Попробуй ещё раз.', uk: 'Помилка. Спробуй ще раз.', be: 'Памылка. Паспрабуй яшчэ раз.', kk: 'Қате. Қайталап көріңіз.', ro: 'Eroare. Încearcă din nou.', uz: 'Xato. Qaytadan urinib ko\'ring.' },
  'error_load':          { ru: 'Ошибка загрузки', uk: 'Помилка завантаження', be: 'Памылка загрузкі', kk: 'Жүктеу қатесі', ro: 'Eroare de încărcare', uz: 'Yuklash xatosi' },
} satisfies Record<string, Record<Lang, string>>

export type StrKey = keyof typeof strings

export function tStr(lang: string, key: StrKey): string {
  const entry = strings[key]
  if (!entry) return key
  return entry[(lang as Lang)] ?? entry['ru'] ?? key
}

export type { Lang }
export default strings

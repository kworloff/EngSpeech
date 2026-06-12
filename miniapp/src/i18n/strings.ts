type Lang = 'ru' | 'uk' | 'be' | 'kk' | 'ro' | 'uz'

const strings: Record<string, Record<Lang, string>> = {
  // Nav
  'nav.home':        { ru: 'Главная', uk: 'Головна', be: 'Галоўная', kk: 'Басты', ro: 'Acasă', uz: 'Bosh' },
  'nav.courses':     { ru: 'Курсы', uk: 'Курси', be: 'Курсы', kk: 'Курстар', ro: 'Cursuri', uz: 'Kurslar' },
  'nav.chat':        { ru: 'Чат', uk: 'Чат', be: 'Чат', kk: 'Чат', ro: 'Chat', uz: 'Chat' },
  'nav.tools':       { ru: 'Инструменты', uk: 'Інструменти', be: 'Інструменты', kk: 'Құралдар', ro: 'Instrumente', uz: 'Vositalar' },
  'nav.progress':    { ru: 'Прогресс', uk: 'Прогрес', be: 'Прагрэс', kk: 'Прогресс', ro: 'Progres', uz: 'Jarayon' },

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

  // Generic
  'loading':             { ru: 'Загрузка...', uk: 'Завантаження...', be: 'Загрузка...', kk: 'Жүктелуде...', ro: 'Se încarcă...', uz: 'Yuklanmoqda...' },
  'error':               { ru: 'Ошибка. Попробуй ещё раз.', uk: 'Помилка. Спробуй ще раз.', be: 'Памылка. Паспрабуй яшчэ раз.', kk: 'Қате. Қайталап көріңіз.', ro: 'Eroare. Încearcă din nou.', uz: 'Xato. Qaytadan urinib ko\'ring.' },
}

export function tStr(lang: string, key: string): string {
  const entry = strings[key]
  if (!entry) return key
  return entry[(lang as Lang)] ?? entry['ru'] ?? key
}

export type { Lang }
export default strings

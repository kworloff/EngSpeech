from typing import TypedDict

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


class Question(TypedDict):
    id: int
    level: str
    type: str          # grammar | vocabulary | reading
    text: str          # paragraph for reading questions (optional)
    question: str
    options: list[str]
    correct: int       # index
    explanation: str


QUESTIONS: list[Question] = [

    # ── A1 ────────────────────────────────────────────────────────────────────

    {"id": 1, "level": "A1", "type": "grammar",
     "text": "",
     "question": "I ___ a student.",
     "options": ["am", "is", "are", "be"],
     "correct": 0,
     "explanation": "С местоимением 'I' используется глагол 'am'."},

    {"id": 2, "level": "A1", "type": "grammar",
     "text": "",
     "question": "There ___ two cats on the sofa.",
     "options": ["is", "are", "am", "be"],
     "correct": 1,
     "explanation": "С множественным числом используется 'are'."},

    {"id": 3, "level": "A1", "type": "vocabulary",
     "text": "",
     "question": "Which word means the opposite of 'big'?",
     "options": ["tall", "small", "heavy", "fast"],
     "correct": 1,
     "explanation": "'Small' — маленький, противоположность 'big' (большой)."},

    {"id": 4, "level": "A1", "type": "grammar",
     "text": "",
     "question": "___ is your name?",
     "options": ["Who", "Where", "What", "How"],
     "correct": 2,
     "explanation": "'What is your name?' — стандартный вопрос о имени."},

    {"id": 5, "level": "A1", "type": "vocabulary",
     "text": "",
     "question": "How many days are in a week?",
     "options": ["Five", "Six", "Seven", "Eight"],
     "correct": 2,
     "explanation": "В неделе 7 дней — seven days."},

    {"id": 6, "level": "A1", "type": "grammar",
     "text": "",
     "question": "She ___ a teacher.",
     "options": ["am", "are", "is", "be"],
     "correct": 2,
     "explanation": "С местоимениями he/she/it используется 'is'."},

    {"id": 7, "level": "A1", "type": "reading",
     "text": "Tom has a dog. The dog is brown. Tom walks his dog every morning.",
     "question": "What colour is Tom's dog?",
     "options": ["Black", "White", "Brown", "Grey"],
     "correct": 2,
     "explanation": "В тексте написано: 'The dog is brown'."},

    {"id": 8, "level": "A1", "type": "vocabulary",
     "text": "",
     "question": "Which word means 'привет'?",
     "options": ["Goodbye", "Sorry", "Hello", "Please"],
     "correct": 2,
     "explanation": "'Hello' — приветствие на английском."},

    # ── A2 ────────────────────────────────────────────────────────────────────

    {"id": 9, "level": "A2", "type": "grammar",
     "text": "",
     "question": "She ___ to school yesterday.",
     "options": ["go", "goes", "going", "went"],
     "correct": 3,
     "explanation": "Прошедшее время глагола 'go' — 'went' (Past Simple)."},

    {"id": 10, "level": "A2", "type": "grammar",
     "text": "",
     "question": "They are ___ football right now.",
     "options": ["play", "played", "plays", "playing"],
     "correct": 3,
     "explanation": "Present Continuous: am/is/are + глагол с -ing."},

    {"id": 11, "level": "A2", "type": "vocabulary",
     "text": "",
     "question": "Which word means 'very tired'?",
     "options": ["Excited", "Exhausted", "Confused", "Bored"],
     "correct": 1,
     "explanation": "'Exhausted' — крайняя усталость, сильнее чем 'tired'."},

    {"id": 12, "level": "A2", "type": "grammar",
     "text": "",
     "question": "I have lived here ___ 2015.",
     "options": ["for", "ago", "from", "since"],
     "correct": 3,
     "explanation": "'Since' используется с конкретной точкой во времени (с 2015 года)."},

    {"id": 13, "level": "A2", "type": "vocabulary",
     "text": "",
     "question": "The shop is ___ the bank and the post office.",
     "options": ["among", "through", "between", "across"],
     "correct": 2,
     "explanation": "'Between' — между двумя объектами."},

    {"id": 14, "level": "A2", "type": "grammar",
     "text": "",
     "question": "I ___ never been to Japan.",
     "options": ["had", "has", "have", "am"],
     "correct": 2,
     "explanation": "С 'I' в Present Perfect используется 'have'."},

    {"id": 15, "level": "A2", "type": "reading",
     "text": "Anna works in a hospital. She starts at 7am and finishes at 3pm. She loves her job because she helps people every day.",
     "question": "Why does Anna love her job?",
     "options": ["Because it pays well", "Because she helps people", "Because it starts early", "Because she works alone"],
     "correct": 1,
     "explanation": "В тексте: 'she loves her job because she helps people'."},

    {"id": 16, "level": "A2", "type": "vocabulary",
     "text": "",
     "question": "What do you call your mother's sister?",
     "options": ["Niece", "Cousin", "Aunt", "Grandmother"],
     "correct": 2,
     "explanation": "Сестра матери — 'aunt' (тётя)."},

    # ── B1 ────────────────────────────────────────────────────────────────────

    {"id": 17, "level": "B1", "type": "grammar",
     "text": "",
     "question": "If it ___ tomorrow, we'll stay home.",
     "options": ["will rain", "rained", "rains", "is raining"],
     "correct": 2,
     "explanation": "В условных предложениях 1-го типа (реальное условие) в if-части используется Present Simple."},

    {"id": 18, "level": "B1", "type": "grammar",
     "text": "",
     "question": "She asked me where I ___.",
     "options": ["live", "am living", "had lived", "lived"],
     "correct": 3,
     "explanation": "В косвенной речи (reported speech) Present Simple → Past Simple."},

    {"id": 19, "level": "B1", "type": "vocabulary",
     "text": "",
     "question": "He decided to ___ up smoking after the doctor's advice.",
     "options": ["take", "pick", "give", "bring"],
     "correct": 2,
     "explanation": "'Give up' — бросить (привычку). Это фразовый глагол."},

    {"id": 20, "level": "B1", "type": "grammar",
     "text": "",
     "question": "This is the most interesting book I ___ ever read.",
     "options": ["had", "has", "am", "have"],
     "correct": 3,
     "explanation": "Present Perfect с 'ever': 'have ever read'."},

    {"id": 21, "level": "B1", "type": "vocabulary",
     "text": "",
     "question": "She's very ___  — she always sees the good side of things.",
     "options": ["pessimistic", "realistic", "critical", "optimistic"],
     "correct": 3,
     "explanation": "'Optimistic' — человек, который видит хорошее в любой ситуации."},

    {"id": 22, "level": "B1", "type": "grammar",
     "text": "",
     "question": "The letter ___ by my assistant yesterday.",
     "options": ["wrote", "has written", "is written", "was written"],
     "correct": 3,
     "explanation": "Пассивный залог в прошедшем времени: was/were + V3."},

    {"id": 23, "level": "B1", "type": "reading",
     "text": "A recent study found that people who read for at least 30 minutes a day have better memory and concentration. The researchers also noted that reading before bed can improve sleep quality, unlike using screens.",
     "question": "According to the study, what is an advantage of reading before bed?",
     "options": ["It improves memory only", "It replaces screen time for entertainment", "It can improve sleep quality", "It increases reading speed"],
     "correct": 2,
     "explanation": "В тексте: 'reading before bed can improve sleep quality'."},

    {"id": 24, "level": "B1", "type": "vocabulary",
     "text": "",
     "question": "We need to ___ a decision before the deadline.",
     "options": ["do", "have", "take", "make"],
     "correct": 3,
     "explanation": "'Make a decision' — принять решение. Устойчивое словосочетание."},

    # ── B2 ────────────────────────────────────────────────────────────────────

    {"id": 25, "level": "B2", "type": "grammar",
     "text": "",
     "question": "If I ___ you, I would accept the offer.",
     "options": ["was", "am", "had been", "were"],
     "correct": 3,
     "explanation": "Условное 2-го типа: If I were you — нереальное условие в настоящем."},

    {"id": 26, "level": "B2", "type": "grammar",
     "text": "",
     "question": "She suggested ___ an earlier start to avoid traffic.",
     "options": ["to make", "make", "that make", "making"],
     "correct": 3,
     "explanation": "После 'suggest' используется герундий (making), не инфинитив."},

    {"id": 27, "level": "B2", "type": "vocabulary",
     "text": "",
     "question": "The new regulations will ___ effect from January.",
     "options": ["make", "have", "bring", "take"],
     "correct": 3,
     "explanation": "'Take effect' — вступить в силу. Устойчивое выражение."},

    {"id": 28, "level": "B2", "type": "grammar",
     "text": "",
     "question": "By the time he arrives, we ___ for three hours.",
     "options": ["will wait", "are waiting", "have waited", "will have been waiting"],
     "correct": 3,
     "explanation": "Future Perfect Continuous: будем ждать уже в течение 3 часов к моменту его прихода."},

    {"id": 29, "level": "B2", "type": "vocabulary",
     "text": "",
     "question": "Not only ___ late, he also forgot his report.",
     "options": ["he arrived", "he did arrive", "did he arrive", "had he arrived"],
     "correct": 2,
     "explanation": "После 'not only' в начале предложения используется инверсия: did he arrive."},

    {"id": 30, "level": "B2", "type": "vocabulary",
     "text": "",
     "question": "Despite working hard, she couldn't ___ her goals.",
     "options": ["achieve", "reach to", "success", "arrive"],
     "correct": 0,
     "explanation": "'Achieve goals' — достичь целей. Правильная коллокация."},

    {"id": 31, "level": "B2", "type": "reading",
     "text": "Remote work has transformed how companies operate. While productivity has largely remained stable, studies indicate a decline in spontaneous collaboration — the kind that happens naturally in office environments. Companies are now investing in digital tools to replicate these interactions, though critics argue that no technology fully substitutes face-to-face communication.",
     "question": "What challenge of remote work does the text highlight?",
     "options": ["Decreased productivity", "Higher company costs", "Reduced spontaneous collaboration", "Lack of digital tools"],
     "correct": 2,
     "explanation": "В тексте: 'a decline in spontaneous collaboration'."},

    {"id": 32, "level": "B2", "type": "vocabulary",
     "text": "",
     "question": "The politician's promises turned out to be ___ — they sounded good but had no substance.",
     "options": ["candid", "rhetoric", "concise", "pragmatic"],
     "correct": 1,
     "explanation": "'Rhetoric' — красивые слова без содержания, пустые обещания."},

    # ── C1 ────────────────────────────────────────────────────────────────────

    {"id": 33, "level": "C1", "type": "grammar",
     "text": "",
     "question": "It is essential that every employee ___ the new protocol.",
     "options": ["follows", "is following", "follow", "will follow"],
     "correct": 2,
     "explanation": "После 'essential that' используется сослагательное наклонение (subjunctive): базовая форма глагола без окончания -s."},

    {"id": 34, "level": "C1", "type": "grammar",
     "text": "",
     "question": "Rarely ___ such commitment in a new employee.",
     "options": ["I have seen", "I saw", "have I seen", "did I see"],
     "correct": 2,
     "explanation": "После отрицательного наречия (Rarely) в начале предложения — инверсия: have I seen."},

    {"id": 35, "level": "C1", "type": "vocabulary",
     "text": "",
     "question": "The merger was ___ with suspicion by the shareholders.",
     "options": ["received", "taken", "met", "treated"],
     "correct": 2,
     "explanation": "'Met with suspicion' — встречено с подозрением. Устойчивое выражение."},

    {"id": 36, "level": "C1", "type": "vocabulary",
     "text": "",
     "question": "The new data ___ the existing theory about climate patterns.",
     "options": ["implicates", "concedes", "corroborates", "alleviates"],
     "correct": 2,
     "explanation": "'Corroborates' — подтверждает, подкрепляет (данными или доказательствами)."},

    {"id": 37, "level": "C1", "type": "grammar",
     "text": "",
     "question": "Had I known about the delays, I ___ a different route.",
     "options": ["would take", "will have taken", "would have taken", "had taken"],
     "correct": 2,
     "explanation": "Условное 3-го типа: Had I known... I would have taken — нереальное условие в прошлом."},

    {"id": 38, "level": "C1", "type": "vocabulary",
     "text": "",
     "question": "The report was ___ — it addressed every aspect of the issue without exception.",
     "options": ["comprehensible", "comprehensive", "considerable", "comprehending"],
     "correct": 1,
     "explanation": "'Comprehensive' — всеобъемлющий, охватывающий всё. 'Comprehensible' — понятный (другое значение)."},

    {"id": 39, "level": "C1", "type": "reading",
     "text": "The concept of 'nudge theory', popularised by Thaler and Sunstein, posits that subtle changes to the environment in which decisions are made can significantly influence behaviour without restricting choice. Governments have increasingly adopted nudge-based policies — from placing healthy food at eye level in cafeterias to redesigning pension enrolment as opt-out rather than opt-in.",
     "question": "What is the key principle of nudge theory according to the text?",
     "options": [
         "Behaviour is changed by restricting choices",
         "Environment changes can influence decisions without limiting freedom",
         "Governments should control what people eat",
         "Pension systems should become compulsory"
     ],
     "correct": 1,
     "explanation": "'Subtle changes to the environment... can significantly influence behaviour without restricting choice'."},

    {"id": 40, "level": "C1", "type": "vocabulary",
     "text": "",
     "question": "After years of conflict, the two sides finally reached a ___ agreement.",
     "options": ["landmark", "landslide", "landscape", "landlocked"],
     "correct": 0,
     "explanation": "'Landmark agreement' — знаковое, историческое соглашение."},

    # ── C2 ────────────────────────────────────────────────────────────────────

    {"id": 41, "level": "C2", "type": "grammar",
     "text": "",
     "question": "No sooner had they sat down ___ the alarm went off.",
     "options": ["when", "then", "than", "as"],
     "correct": 2,
     "explanation": "'No sooner... than' — не успели... как. Устойчивая конструкция с инверсией."},

    {"id": 42, "level": "C2", "type": "vocabulary",
     "text": "",
     "question": "His argument appeared convincing but was ultimately ___: it sounded logical while being fundamentally flawed.",
     "options": ["tenuous", "specious", "ambiguous", "pedantic"],
     "correct": 1,
     "explanation": "'Specious' — кажущийся правильным, но на самом деле ошибочный. Ложно убедительный."},

    {"id": 43, "level": "C2", "type": "grammar",
     "text": "",
     "question": "Supposing you ___ offered the position, would you relocate?",
     "options": ["are", "be", "were", "had been"],
     "correct": 2,
     "explanation": "'Supposing you were' — условное наклонение для гипотетических ситуаций."},

    {"id": 44, "level": "C2", "type": "vocabulary",
     "text": "",
     "question": "The author's use of ___ — saying 'not bad' to mean 'excellent' — adds irony to the text.",
     "options": ["hyperbole", "litotes", "alliteration", "euphemism"],
     "correct": 1,
     "explanation": "'Litotes' — намеренное преуменьшение с отрицанием (not bad = very good)."},

    {"id": 45, "level": "C2", "type": "grammar",
     "text": "",
     "question": "The findings were so counterintuitive ___ the researchers repeated the experiment three times.",
     "options": ["that", "as", "which", "so"],
     "correct": 0,
     "explanation": "'So... that' — настолько... что. Конструкция степени и результата."},

    {"id": 46, "level": "C2", "type": "vocabulary",
     "text": "",
     "question": "The whistleblower's revelations proved ___ for the administration, triggering multiple investigations.",
     "options": ["detrimental", "inconsequential", "ephemeral", "seminal"],
     "correct": 0,
     "explanation": "'Detrimental' — вредный, пагубный. Привёл к серьёзным последствиям."},

    {"id": 47, "level": "C2", "type": "reading",
     "text": "Critics of degrowth economics argue that curtailing GDP expansion in wealthy nations, while theoretically appealing from an ecological standpoint, fails to account for the intricate dependencies between Northern economies and the development trajectories of the Global South. Reducing consumption in isolation, they contend, risks entrenching existing inequalities rather than dismantling them.",
     "question": "What is the central criticism of degrowth economics presented in the text?",
     "options": [
         "It is ecologically unsound",
         "It ignores the link between wealthy economies and developing nations",
         "It promotes overconsumption in the Global South",
         "It reduces GDP too rapidly"
     ],
     "correct": 1,
     "explanation": "Критики утверждают, что сокращение роста не учитывает зависимость между экономиками Севера и Глобального Юга."},

    {"id": 48, "level": "C2", "type": "vocabulary",
     "text": "",
     "question": "The diplomat's carefully ___ response avoided committing to any position.",
     "options": ["conceived", "worded", "drafted", "calibrated"],
     "correct": 3,
     "explanation": "'Carefully calibrated' — тщательно выверенный, рассчитанный. Подчёркивает точный расчёт."},
]


def get_questions_by_level(level: str) -> list[Question]:
    return [q for q in QUESTIONS if q["level"] == level]


def get_question_by_id(qid: int) -> Question | None:
    return next((q for q in QUESTIONS if q["id"] == qid), None)

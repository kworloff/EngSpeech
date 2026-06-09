"""add lesson_courses and user_course_progress + seed initial courses

Revision ID: 014
Revises: 013
Create Date: 2026-06-09
"""
import json

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


# ── Seed: ~20 courses across 5 sections ──────────────────────────────────────
# Order within section follows progression. gate_course_slug means
# "open only when user finished that course with avg >= 70%".
COURSES = [
    # ── Grammar (A1 → B2) ────
    dict(section_slug="grammar", slug="grammar_a1_be_have_do",
         title="A1 · Be / Have / Do",
         description="Базовые глаголы — фундамент английских предложений.",
         level="A1", order=10, gate=None,
         topics=[
             "Глагол to be: am / is / are",
             "to be в отрицательной форме",
             "to be в вопросах",
             "Глагол have / has",
             "Глагол do / does",
             "Personal pronouns: I, you, he, she, it",
             "Possessive: my, your, his, her",
             "Простые ответы Yes/No",
         ]),
    dict(section_slug="grammar", slug="grammar_a1_articles",
         title="A1 · Артикли a / an / the",
         description="Когда какой артикль ставить.",
         level="A1", order=20, gate=None,
         topics=[
             "Неопределённый артикль a",
             "Артикль an перед гласными",
             "Определённый артикль the",
             "Нулевой артикль (без артикля)",
             "Артикли с именами и странами",
             "Артикли с едой и языками",
         ]),
    dict(section_slug="grammar", slug="grammar_a2_present_simple_continuous",
         title="A2 · Present Simple vs Continuous",
         description="Разница между обычными действиями и действиями сейчас.",
         level="A2", order=30, gate="grammar_a1_be_have_do",
         topics=[
             "Present Simple — обычные действия",
             "Present Simple — третье лицо -s/-es",
             "Present Continuous — сейчас",
             "Present Continuous — временный период",
             "Stative verbs (love, know, want — без -ing)",
             "Маркеры времени: always, now, usually",
             "Сравнение Simple vs Continuous",
             "Контрольный микс",
         ]),
    dict(section_slug="grammar", slug="grammar_a2_past_simple",
         title="A2 · Past Simple",
         description="Прошедшее простое — правильные и неправильные глаголы.",
         level="A2", order=40, gate="grammar_a2_present_simple_continuous",
         topics=[
             "Past Simple правильных глаголов",
             "Неправильные глаголы — 10 самых частых",
             "Past Simple — отрицания с didn't",
             "Past Simple — вопросы с did",
             "Маркеры: yesterday, ago, last",
             "Past Simple глагола to be: was/were",
             "Wh-вопросы в прошлом",
         ]),
    dict(section_slug="grammar", slug="grammar_b1_present_perfect",
         title="B1 · Времена Perfect",
         description="Present Perfect, Past Perfect и когда они нужны.",
         level="B1", order=50, gate="grammar_a2_past_simple",
         topics=[
             "Present Perfect — базовая структура",
             "just / already / yet",
             "since / for",
             "ever / never",
             "Present Perfect Continuous",
             "Past Perfect — действие до действия",
             "Past Perfect Continuous",
             "Mixed Perfect — практика",
         ]),
    dict(section_slug="grammar", slug="grammar_b1_conditionals",
         title="B1 · Conditionals 0/1/2",
         description="Условные предложения — если бы да кабы.",
         level="B1", order=60, gate="grammar_b1_present_perfect",
         topics=[
             "Zero Conditional — общие истины",
             "First Conditional — реальное будущее",
             "Second Conditional — нереальное настоящее",
             "When vs If",
             "unless / as long as",
             "Mixed conditionals — practice",
         ]),
    dict(section_slug="grammar", slug="grammar_b2_passive_voice",
         title="B2 · Passive Voice",
         description="Страдательный залог во всех временах.",
         level="B2", order=70, gate="grammar_b1_conditionals",
         topics=[
             "Passive в Present Simple",
             "Passive в Past Simple",
             "Passive в Perfect",
             "Passive с модальными глаголами",
             "Когда использовать passive",
             "by + agent",
             "Преобразование active → passive",
         ]),
    dict(section_slug="grammar", slug="grammar_b2_reported_speech",
         title="B2 · Reported Speech",
         description="Косвенная речь — как пересказать чужие слова.",
         level="B2", order=80, gate="grammar_b2_passive_voice",
         topics=[
             "Reported statements",
             "Сдвиг времён",
             "Reported questions",
             "Reported commands и requests",
             "Слова времени: today→that day, tomorrow→the next day",
             "say vs tell",
         ]),

    # ── Phrasal verbs ────
    dict(section_slug="phrasal", slug="phrasal_get",
         title="Phrasal verbs с GET",
         description="get up, get on, get over, get into — все смыслы.",
         level="A2", order=10, gate=None,
         topics=[
             "get up — вставать",
             "get on — садиться в транспорт",
             "get over — преодолевать",
             "get into — увлекаться",
             "get along with — ладить",
             "get back — возвращаться",
         ]),
    dict(section_slug="phrasal", slug="phrasal_take",
         title="Phrasal verbs с TAKE",
         description="take off, take after, take up — что значат.",
         level="B1", order=20, gate=None,
         topics=[
             "take off — взлетать / снимать одежду",
             "take after — быть похожим на",
             "take up — начать заниматься",
             "take care of — заботиться",
             "take down — записывать",
             "take over — взять под контроль",
         ]),
    dict(section_slug="phrasal", slug="phrasal_look",
         title="Phrasal verbs с LOOK",
         description="look up, look out, look after, look forward to.",
         level="A2", order=30, gate=None,
         topics=[
             "look up — искать в словаре",
             "look out — берегись",
             "look after — присматривать",
             "look forward to — ждать с нетерпением",
             "look into — расследовать",
             "look down on — смотреть свысока",
         ]),
    dict(section_slug="phrasal", slug="phrasal_break",
         title="Phrasal verbs с BREAK",
         description="break up, break down, break in — обиходные.",
         level="B1", order=40, gate=None,
         topics=[
             "break up — расставаться",
             "break down — сломаться",
             "break into — взламывать",
             "break out — вспыхивать",
             "break off — прерывать",
             "break through — прорываться",
         ]),

    # ── False friends ────
    dict(section_slug="false_friends", slug="false_friends_classic",
         title="Классические ловушки",
         description="actual, magazine, fabric и другие коварные слова.",
         level="A2", order=10, gate=None,
         topics=[
             "actual ≠ актуальный (= фактический)",
             "magazine ≠ магазин (= журнал)",
             "fabric ≠ фабрика (= ткань)",
             "biscuit ≠ бисквит (= печенье)",
             "intelligent ≠ интеллигентный (= умный)",
             "sympathy ≠ симпатия (= сочувствие)",
         ]),
    dict(section_slug="false_friends", slug="false_friends_business",
         title="False friends в бизнесе",
         description="Слова в офисной переписке которые обманывают русских.",
         level="B1", order=20, gate=None,
         topics=[
             "principal ≠ принцип (= главный)",
             "decade ≠ декада (= десятилетие)",
             "concrete ≠ конкретный (= бетонный)",
             "accurate ≠ аккуратный (= точный)",
             "complexion ≠ комплекция (= цвет лица)",
             "anecdote ≠ анекдот (= случай из жизни)",
         ]),
    dict(section_slug="false_friends", slug="false_friends_daily",
         title="В повседневной речи",
         description="Слова которые проскакивают в обычных диалогах.",
         level="A2", order=30, gate=None,
         topics=[
             "list ≠ лист (бумаги) (= список)",
             "lunatic ≠ лунатик (= сумасшедший)",
             "wagon ≠ вагон (= тележка)",
             "data ≠ дата (= данные)",
             "cabinet ≠ кабинет (= шкаф / правительство)",
             "drama ≠ драма (= театральная пьеса)",
         ]),

    # ── Pronunciation ────
    dict(section_slug="pronunciation", slug="pron_th",
         title="Звук TH — language vs tongue",
         description="Учимся произносить /θ/ и /ð/ без шипения.",
         level="A1", order=10, gate=None,
         topics=[
             "Звук /θ/ — глухой TH (think, three)",
             "Звук /ð/ — звонкий TH (this, the)",
             "Минимальные пары: think / sink",
             "TH в начале слова",
             "TH в середине и конце",
             "Скороговорки с TH",
         ]),
    dict(section_slug="pronunciation", slug="pron_w_v",
         title="W vs V — главная боль русских",
         description="Перестаём говорить 'wery' вместо 'very'.",
         level="A1", order=20, gate=None,
         topics=[
             "Звук /w/ — губы трубочкой",
             "Звук /v/ — верхние зубы на нижней губе",
             "Минимальные пары: vest / west",
             "Слова с W: water, when, where",
             "Слова с V: very, voice, voice",
             "Контрольная практика W vs V",
         ]),
    dict(section_slug="pronunciation", slug="pron_r",
         title="Английская R",
         description="Ставим американскую и британскую R.",
         level="A2", order=30, gate=None,
         topics=[
             "Положение языка для R",
             "R в начале слова",
             "R в середине и конце (rhotic vs non-rhotic)",
             "Linking R между словами",
             "Слова-ловушки: world, girl, learn",
             "Тренировка с минимальными парами",
         ]),
    dict(section_slug="pronunciation", slug="pron_schwa",
         title="Schwa /ə/ — секрет беглости",
         description="Самый частый звук английского — научись его слышать.",
         level="B1", order=40, gate=None,
         topics=[
             "Что такое schwa и где он живёт",
             "Schwa в безударных слогах",
             "Schwa в служебных словах (a, the, of)",
             "Schwa в окончаниях -er, -or, -ar",
             "Reduction: 'to' → /tə/",
             "Практика на коротких фразах",
         ]),

    # ── Slang ────
    dict(section_slug="slang", slug="slang_genz",
         title="Gen Z сленг 2026",
         description="rizz, slay, no cap, bussin — как живые носители.",
         level="B1", order=10, gate=None,
         topics=[
             "rizz — обаяние",
             "slay — отжигать, делать круто",
             "no cap — без вранья",
             "bussin — невероятно вкусно",
             "delulu — заблуждаться",
             "lowkey / highkey — тихонько / откровенно",
         ]),
    dict(section_slug="slang", slug="slang_office",
         title="Офисный сленг",
         description="touch base, circle back, low-hanging fruit — речь в команде.",
         level="B2", order=20, gate=None,
         topics=[
             "touch base — связаться",
             "circle back — вернуться к теме",
             "low-hanging fruit — простая задача",
             "move the needle — реально повлиять",
             "ping me — напиши мне",
             "deep dive — глубокое погружение",
         ]),
    dict(section_slug="slang", slug="slang_dating",
         title="Сленг знакомств",
         description="ghosting, situationship, simp — словарь Tinder.",
         level="B1", order=30, gate=None,
         topics=[
             "ghosting — пропасть без объяснений",
             "situationship — недо-отношения",
             "simp — слишком стараться",
             "red flag / green flag",
             "love bombing — заваливать вниманием",
             "breadcrumbing — кормить крошками внимания",
         ]),
    dict(section_slug="slang", slug="slang_idioms",
         title="Идиомы каждый день",
         description="hit the books, piece of cake — звучи как носитель.",
         level="A2", order=40, gate=None,
         topics=[
             "piece of cake — пустяк",
             "hit the books — засесть за учёбу",
             "break a leg — ни пуха ни пера",
             "under the weather — приболел",
             "spill the beans — выдать секрет",
             "the ball is in your court — твой ход",
         ]),
]


def upgrade() -> None:
    lc = op.create_table(
        "lesson_courses",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("section_slug", sa.String(32), nullable=False, index=True),
        sa.Column("slug", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("description", sa.String(256), nullable=False, server_default=""),
        sa.Column("level", sa.String(8), nullable=False),
        sa.Column("order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("topics", JSONB, nullable=False, server_default="[]"),
        sa.Column("gate_course_id", sa.Integer,
                  sa.ForeignKey("lesson_courses.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "user_course_progress",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger,
                  sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("course_id", sa.Integer,
                  sa.ForeignKey("lesson_courses.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("current_idx", sa.Integer, nullable=False, server_default="0"),
        sa.Column("scores", JSONB, nullable=False, server_default="[]"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "course_id", name="uq_user_course"),
    )

    # ── Seed courses ──
    # First pass: insert without gate_course_id (FK self-reference).
    rows = [
        {
            "section_slug": c["section_slug"],
            "slug":         c["slug"],
            "title":        c["title"],
            "description":  c["description"],
            "level":        c["level"],
            "order":        c["order"],
            "topics":       json.dumps(c["topics"], ensure_ascii=False),
            "gate_course_id": None,
            "is_active":    True,
        }
        for c in COURSES
    ]
    op.bulk_insert(lc, rows)

    # Second pass: resolve gate slugs → ids and update.
    conn = op.get_bind()
    for c in COURSES:
        if not c["gate"]:
            continue
        conn.execute(
            sa.text(
                "UPDATE lesson_courses SET gate_course_id = "
                "(SELECT id FROM lesson_courses WHERE slug = :gate_slug) "
                "WHERE slug = :slug"
            ),
            {"gate_slug": c["gate"], "slug": c["slug"]},
        )


def downgrade() -> None:
    op.drop_table("user_course_progress")
    op.drop_table("lesson_courses")

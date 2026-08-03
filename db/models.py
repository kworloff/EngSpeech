from datetime import date, datetime
from enum import Enum as PyEnum

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class SubscriptionPlan(str, PyEnum):
    FREE = "free"
    BASIC = "basic"
    PRO = "pro"
    PREMIUM = "premium"


class CefrLevel(str, PyEnum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"
    UNKNOWN = "unknown"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # telegram_id
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str] = mapped_column(String(128))
    language_code: Mapped[str | None] = mapped_column(String(16), nullable=True)

    level: Mapped[str] = mapped_column(String(8), default=CefrLevel.UNKNOWN)
    xp: Mapped[int] = mapped_column(Integer, default=0)

    subscription: Mapped[str] = mapped_column(String(16), default=SubscriptionPlan.FREE)
    subscription_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    subscription_via_promo: Mapped[bool] = mapped_column(Boolean, default=False)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, index=True)  # user blocked the bot
    blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tokens: Mapped[int] = mapped_column(Integer, default=0)

    messages_today: Mapped[int] = mapped_column(Integer, default=0)
    voices_today: Mapped[int] = mapped_column(Integer, default=0)
    total_messages: Mapped[int] = mapped_column(Integer, default=0)
    limits_reset_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    weak_topics: Mapped[list] = mapped_column(JSONB, default=list)
    memory: Mapped[dict] = mapped_column(JSONB, default=dict)
    activity_log: Mapped[dict] = mapped_column(JSONB, default=dict)
    lessons_history: Mapped[dict] = mapped_column(JSONB, default=dict)

    streak: Mapped[int] = mapped_column(Integer, default=0)
    streak_xp: Mapped[int] = mapped_column(Integer, default=0)
    last_active: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_share_reward_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    referred_by: Mapped[int | None] = mapped_column(BigInteger, index=True)

    checkin_topic: Mapped[str | None] = mapped_column(String(256), nullable=True)
    checkin_streak: Mapped[int] = mapped_column(Integer, default=0)
    checkin_last_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    target_accent: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "american" | "british" | "neutral"
    trial_used: Mapped[bool] = mapped_column(Boolean, default=False)
    native_lang: Mapped[str] = mapped_column(String(8), default="ru")  # ru/uk/be/kk/ro/uz

    acquisition_source: Mapped[str | None] = mapped_column(String(64), nullable=True)  # start-параметр рекламной ссылки (UTM-подобная метка)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    words: Mapped[list["Word"]] = relationship(back_populates="user", lazy="noload")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="user", lazy="noload")


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    plan: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True)

    user: Mapped["User"] = relationship(back_populates="subscriptions")


class TokenTransaction(Base):
    __tablename__ = "token_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    amount: Mapped[int] = mapped_column(Integer)  # positive = purchase, negative = spend
    description: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Word(Base):
    __tablename__ = "words"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    word: Mapped[str] = mapped_column(String(128))
    translation: Mapped[str] = mapped_column(String(256))
    transcription: Mapped[str | None] = mapped_column(String(128))
    examples: Mapped[list] = mapped_column(JSONB, default=list)
    topic: Mapped[str | None] = mapped_column(String(64))

    # SM-2 spaced repetition fields
    next_review: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    interval: Mapped[int] = mapped_column(Integer, default=1)  # days
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="words")


class Promocode(Base):
    __tablename__ = "promocodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    plan: Mapped[str] = mapped_column(String(16))
    days: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    max_activations: Mapped[int] = mapped_column(Integer)
    activations_count: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(BigInteger)


class PromocodeActivation(Base):
    __tablename__ = "promocode_activations"
    __table_args__ = (UniqueConstraint("promocode_id", "user_id", name="uq_promo_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    promocode_id: Mapped[int] = mapped_column(Integer, ForeignKey("promocodes.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FunnelEvent(Base):
    __tablename__ = "funnel_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    event: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FeatureEvent(Base):
    __tablename__ = "feature_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    feature: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class ShadowingSession(Base):
    __tablename__ = "shadowing_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    phrase: Mapped[str] = mapped_column(String(512))
    attempt: Mapped[str | None] = mapped_column(String(512), nullable=True)
    score: Mapped[int] = mapped_column(Integer, default=0)
    wrong_words: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PronunciationSession(Base):
    __tablename__ = "pronunciation_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    accuracy: Mapped[float] = mapped_column(Float)
    fluency: Mapped[float] = mapped_column(Float)
    overall: Mapped[float] = mapped_column(Float)
    wpm: Mapped[float] = mapped_column(Float)
    word_count: Mapped[int] = mapped_column(Integer)
    duration: Mapped[float] = mapped_column(Float)
    problem_words: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8))   # "RUB" or "XTR"
    method: Mapped[str] = mapped_column(String(16))    # "stars", "crypto", "sbp"
    plan: Mapped[str] = mapped_column(String(32))      # "basic", "pro", "premium", "tokens_sm", etc.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Duel(Base):
    __tablename__ = "duels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenger_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opponent_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    level: Mapped[str] = mapped_column(String(8))
    questions: Mapped[list] = mapped_column(JSONB, default=list)
    challenger_answers: Mapped[list] = mapped_column(JSONB, default=list)
    opponent_answers: Mapped[list] = mapped_column(JSONB, default=list)
    challenger_score: Mapped[int] = mapped_column(Integer, default=0)
    opponent_score: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)  # pending / in_progress / done / expired
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GiftCode(Base):
    __tablename__ = "gift_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    gifter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    recipient_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"))
    plan: Mapped[str] = mapped_column(String(16))
    days: Mapped[int] = mapped_column(Integer)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LessonCourse(Base):
    """Структурированный курс — упорядоченный список тем, который пользователь проходит последовательно."""
    __tablename__ = "lesson_courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_slug: Mapped[str] = mapped_column(String(32), index=True)  # grammar / phrasal / false_friends / pronunciation / slang
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(String(256), default="")
    level: Mapped[str] = mapped_column(String(8))     # A1..C2
    order: Mapped[int] = mapped_column(Integer, default=0)
    topics: Mapped[list] = mapped_column(JSONB, default=list)   # ["Present Perfect basics", "just/already/yet", ...]
    gate_course_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("lesson_courses.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class UserCourseProgress(Base):
    """Прогресс пользователя по курсу: индекс текущего урока + массив результатов."""
    __tablename__ = "user_course_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(Integer, ForeignKey("lesson_courses.id", ondelete="CASCADE"), index=True)
    current_idx: Mapped[int] = mapped_column(Integer, default=0)       # индекс следующего урока для прохождения
    scores: Mapped[list] = mapped_column(JSONB, default=list)          # [{"idx":0,"pct":80}, ...]
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ChatMessage(Base):
    """История переписки пользователя с ботом (последние 100 сообщений)."""
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(8))   # 'user' | 'bot'
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

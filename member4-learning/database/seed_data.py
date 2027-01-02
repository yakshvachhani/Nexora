"""Idempotent database seeder for SmartMoney Member 4 Learning Service."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.learning import (
    LearnAchievement,
    LearnChapter,
    LearnCourse,
    LearnCourseCategory,
    LearnDailyFact,
    LearnGlossary,
    LearnGlossaryTranslation,
    LearnLesson,
    LearnLessonTranslation,
    LearnQuestion,
    LearnQuestionOption,
    LearnQuiz,
)
from database.content.glossary_seed import GLOSSARY_ENTRIES
from database.content.lessons_seed import CATEGORIES_DATA, GU_PREFIX, HI_PREFIX, LESSONS_DATA
from database.content.quizzes_seed import ACHIEVEMENTS_DATA, DAILY_FACTS_DATA, QUESTIONS_DATA, QUIZZES_META


def seed_all(db: Session) -> dict:
    """Populate categories, courses, chapters, lessons, glossary, quizzes, achievements, and facts idempotently."""
    # Fast-path: avoid hundreds of sequential remote round-trips when content is already seeded
    existing_cats = db.scalar(select(func.count(LearnCourseCategory.id))) or 0
    existing_lessons = db.scalar(select(func.count(LearnLesson.id))) or 0
    existing_glossary = db.scalar(select(func.count(LearnGlossary.id))) or 0
    existing_quizzes = db.scalar(select(func.count(LearnQuiz.id))) or 0
    existing_questions = db.scalar(select(func.count(LearnQuestion.id))) or 0
    existing_achievements = db.scalar(select(func.count(LearnAchievement.id))) or 0
    existing_facts = db.scalar(select(func.count(LearnDailyFact.id))) or 0
    if (
        existing_cats >= len(CATEGORIES_DATA)
        and existing_lessons >= len(LESSONS_DATA)
        and existing_glossary >= len(GLOSSARY_ENTRIES)
        and existing_quizzes >= len(QUIZZES_META)
        and existing_questions >= len(QUESTIONS_DATA)
        and existing_achievements >= len(ACHIEVEMENTS_DATA)
        and existing_facts >= len(DAILY_FACTS_DATA)
    ):
        return {
            "categories": existing_cats,
            "courses": db.scalar(select(func.count(LearnCourse.id))) or 0,
            "lessons": existing_lessons,
            "glossary_terms": existing_glossary,
            "quizzes": existing_quizzes,
            "questions": existing_questions,
            "daily_facts": existing_facts,
            "achievements": existing_achievements,
        }

    # 1. Categories & Courses (15 categories, 15 courses)
    cat_by_slug = {}
    course_by_cat_slug = {}
    chapter_by_cat_slug = {}

    for slug, topic_id, t_en, t_hi, t_gu, desc_en, icon, order in CATEGORIES_DATA:
        cat = db.scalar(select(LearnCourseCategory).where(LearnCourseCategory.slug == slug))
        if cat is None:
            cat = LearnCourseCategory(
                slug=slug,
                topic_id=topic_id,
                title_en=t_en,
                title_hi=t_hi,
                title_gu=t_gu,
                description_en=desc_en,
                icon=icon,
                display_order=order,
            )
            db.add(cat)
            db.flush()
        cat_by_slug[slug] = cat

        course_slug = f"course-{slug}"
        course = db.scalar(select(LearnCourse).where(LearnCourse.slug == course_slug))
        if course is None:
            course = LearnCourse(
                category_id=cat.id,
                slug=course_slug,
                topic_id=topic_id,
                level="beginner" if order <= 5 else ("intermediate" if order <= 12 else "beginner"),
                title_en=f"{t_en} Mastery",
                title_hi=f"{t_hi} पाठ्यक्रम",
                title_gu=f"{t_gu} અભ્યાસક્રમ",
                summary_en=desc_en,
                estimated_minutes=15,
                review_status="ai_draft",
                is_published=True,
            )
            db.add(course)
            db.flush()
        course_by_cat_slug[slug] = course

        chapter = db.scalar(
            select(LearnChapter).where(
                LearnChapter.course_id == course.id, LearnChapter.chapter_order == 1
            )
        )
        if chapter is None:
            chapter = LearnChapter(
                course_id=course.id,
                chapter_order=1,
                title_en=f"Core Concepts in {t_en}",
                title_hi=f"{t_hi} के मुख्य सिद्धांत",
                title_gu=f"{t_gu} ના મુખ્ય ખ્યાલો",
            )
            db.add(chapter)
            db.flush()
        chapter_by_cat_slug[slug] = chapter

    # 2. Lessons + en/hi/gu Translations (30 complete lessons)
    lesson_order_counter = {}
    for item in LESSONS_DATA:
        (
            cat_slug,
            slug,
            topic_id,
            difficulty,
            minutes,
            calc_slug,
            article_id,
            title_en,
            title_hi,
            title_gu,
            summary_en,
            body_en,
            example_en,
            takeaways_en,
            ex_q,
            ex_a,
        ) = item
        lesson_order_counter[cat_slug] = lesson_order_counter.get(cat_slug, 0) + 1
        lsn = db.scalar(select(LearnLesson).where(LearnLesson.slug == slug))
        if lsn is None:
            lsn = LearnLesson(
                chapter_id=chapter_by_cat_slug[cat_slug].id,
                slug=slug,
                topic_id=topic_id,
                lesson_order=lesson_order_counter[cat_slug],
                difficulty=difficulty,
                reading_minutes=minutes,
                related_calculator=calc_slug,
                related_news_article_id=article_id,
                review_status="ai_draft",
                is_published=True,
            )
            db.add(lsn)
            db.flush()

            translations = [
                (
                    "en",
                    title_en,
                    summary_en,
                    body_en,
                    example_en,
                    takeaways_en,
                    {"question": ex_q, "answer": ex_a},
                    "ai_draft",
                ),
                (
                    "hi",
                    title_hi,
                    f"{HI_PREFIX['summary']}{summary_en}",
                    f"{title_hi}\n\n{body_en}{HI_PREFIX['body_note']}",
                    f"उदाहरण: {example_en}",
                    takeaways_en,
                    {"question": ex_q, "answer": ex_a},
                    "unreviewed",
                ),
                (
                    "gu",
                    title_gu,
                    f"{GU_PREFIX['summary']}{summary_en}",
                    f"{title_gu}\n\n{body_en}{GU_PREFIX['body_note']}",
                    f"ઉદાહરણ: {example_en}",
                    takeaways_en,
                    {"question": ex_q, "answer": ex_a},
                    "unreviewed",
                ),
            ]
            for lang, t_title, t_sum, t_body, t_ex, t_take, t_interact, t_status in translations:
                db.add(
                    LearnLessonTranslation(
                        lesson_id=lsn.id,
                        language=lang,
                        title=t_title,
                        summary=t_sum,
                        content_markdown=t_body,
                        indian_example=t_ex,
                        key_takeaways=t_take,
                        interactive_exercise=t_interact,
                        review_status=t_status,
                    )
                )

    # 3. Glossary (104 entries, en/hi/gu)
    for (
        slug,
        term_en,
        topic_id,
        def_en,
        ex_en,
        term_hi,
        def_hi,
        term_gu,
        def_gu,
        related_terms,
        lesson_slug,
        calc_slug,
    ) in GLOSSARY_ENTRIES:
        g = db.scalar(select(LearnGlossary).where(LearnGlossary.term_slug == slug))
        if g is None:
            g = LearnGlossary(
                term_slug=slug,
                term_en=term_en,
                topic_id=topic_id,
                related_terms=related_terms,
                related_lesson_slug=lesson_slug,
                related_calculator=calc_slug,
                review_status="ai_draft",
            )
            db.add(g)
            db.flush()
            for lang, loc_term, loc_def, status in [
                ("en", term_en, def_en, "ai_draft"),
                ("hi", term_hi, def_hi, "unreviewed"),
                ("gu", term_gu, def_gu, "unreviewed"),
            ]:
                db.add(
                    LearnGlossaryTranslation(
                        glossary_id=g.id,
                        language=lang,
                        term_localized=loc_term,
                        definition=loc_def,
                        example_text=ex_en,
                        review_status=status,
                    )
                )

    # 4. Quizzes & Questions (18 quizzes, 115 questions)
    quiz_by_slug = {}
    for slug, qtype, topic_id, diff, t_en, t_hi, t_gu, time_lim in QUIZZES_META:
        qz = db.scalar(select(LearnQuiz).where(LearnQuiz.slug == slug))
        if qz is None:
            qz = LearnQuiz(
                slug=slug,
                quiz_type=qtype,
                topic_id=topic_id,
                difficulty=diff,
                title_en=t_en,
                title_hi=t_hi,
                title_gu=t_gu,
                time_limit_seconds=time_lim,
                review_status="ai_draft",
            )
            db.add(qz)
            db.flush()
        quiz_by_slug[slug] = qz

    existing_q_count = db.scalar(select(func.count(LearnQuestion.id))) or 0
    if existing_q_count == 0:
        order_by_quiz = {}
        for qd in QUESTIONS_DATA:
            q_slug = qd["quiz_slug"]
            qz = quiz_by_slug[q_slug]
            order_by_quiz[q_slug] = order_by_quiz.get(q_slug, 0) + 1
            q_obj = LearnQuestion(
                quiz_id=qz.id,
                topic_id=qd["topic_id"],
                question_type=qd["question_type"],
                difficulty=qd["difficulty"],
                question_order=order_by_quiz[q_slug],
                prompt_en=qd["prompt_en"],
                prompt_hi=qd["prompt_hi"],
                prompt_gu=qd["prompt_gu"],
                explanation_en=qd["explanation_en"],
                explanation_hi=qd["explanation_hi"],
                explanation_gu=qd["explanation_gu"],
                related_lesson_slug=qd["lesson_slug"],
                related_calculator=qd["calc_slug"],
                review_status="ai_draft",
            )
            db.add(q_obj)
            db.flush()
            for opt_idx, (l_en, l_hi, l_gu, is_ok) in enumerate(qd["options"], start=1):
                db.add(
                    LearnQuestionOption(
                        question_id=q_obj.id,
                        option_order=opt_idx,
                        label_en=l_en,
                        label_hi=l_hi,
                        label_gu=l_gu,
                        is_correct=is_ok,
                    )
                )

    # 5. Achievements & Daily Facts
    for code, t_en, t_hi, t_gu, desc_en, xp, icon in ACHIEVEMENTS_DATA:
        if db.scalar(select(LearnAchievement).where(LearnAchievement.code == code)) is None:
            db.add(
                LearnAchievement(
                    code=code,
                    title_en=t_en,
                    title_hi=t_hi,
                    title_gu=t_gu,
                    description_en=desc_en,
                    xp_reward=xp,
                    badge_icon=icon,
                )
            )

    if (db.scalar(select(func.count(LearnDailyFact.id))) or 0) == 0:
        for idx, (topic_id, f_en, f_hi, f_gu, src) in enumerate(DAILY_FACTS_DATA, start=1):
            db.add(
                LearnDailyFact(
                    topic_id=topic_id,
                    fact_en=f_en,
                    fact_hi=f_hi,
                    fact_gu=f_gu,
                    source_ref=src,
                    display_order=idx,
                )
            )

    db.commit()
    return {
        "categories": db.scalar(select(func.count(LearnCourseCategory.id))) or 0,
        "courses": db.scalar(select(func.count(LearnCourse.id))) or 0,
        "lessons": db.scalar(select(func.count(LearnLesson.id))) or 0,
        "glossary_terms": db.scalar(select(func.count(LearnGlossary.id))) or 0,
        "quizzes": db.scalar(select(func.count(LearnQuiz.id))) or 0,
        "questions": db.scalar(select(func.count(LearnQuestion.id))) or 0,
        "daily_facts": db.scalar(select(func.count(LearnDailyFact.id))) or 0,
        "achievements": db.scalar(select(func.count(LearnAchievement.id))) or 0,
    }

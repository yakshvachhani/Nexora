-- Idempotent PostgreSQL / Supabase migration for member4-learning (auto-verified against SQLAlchemy ORM)
-- Safe to run multiple times: uses IF NOT EXISTS and preserves existing data.

CREATE TABLE IF NOT EXISTS learn_achievements (
	id SERIAL NOT NULL, 
	code VARCHAR(64) NOT NULL, 
	title_en VARCHAR(120) NOT NULL, 
	title_hi VARCHAR(120) NOT NULL, 
	title_gu VARCHAR(120) NOT NULL, 
	description_en VARCHAR(300) NOT NULL, 
	xp_reward INTEGER NOT NULL, 
	badge_icon VARCHAR(64) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_achievements_code ON learn_achievements (code);

CREATE TABLE IF NOT EXISTS learn_course_categories (
	id SERIAL NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	title_en VARCHAR(150) NOT NULL, 
	title_hi VARCHAR(150) NOT NULL, 
	title_gu VARCHAR(150) NOT NULL, 
	description_en TEXT NOT NULL, 
	icon VARCHAR(64) NOT NULL, 
	display_order INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_course_categories_slug ON learn_course_categories (slug);

CREATE INDEX IF NOT EXISTS ix_learn_course_categories_topic_id ON learn_course_categories (topic_id);

CREATE TABLE IF NOT EXISTS learn_daily_facts (
	id SERIAL NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	fact_en TEXT NOT NULL, 
	fact_hi TEXT NOT NULL, 
	fact_gu TEXT NOT NULL, 
	source_ref VARCHAR(255), 
	display_order INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_learn_daily_facts_topic_id ON learn_daily_facts (topic_id);

CREATE TABLE IF NOT EXISTS learn_glossary (
	id SERIAL NOT NULL, 
	term_slug VARCHAR(100) NOT NULL, 
	term_en VARCHAR(150) NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	related_terms JSON NOT NULL, 
	related_lesson_slug VARCHAR(120), 
	related_calculator VARCHAR(64), 
	review_status VARCHAR(32) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_learn_glossary_term_en ON learn_glossary (term_en);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_glossary_term_slug ON learn_glossary (term_slug);

CREATE INDEX IF NOT EXISTS ix_learn_glossary_topic_id ON learn_glossary (topic_id);

CREATE TABLE IF NOT EXISTS learn_knowledge_scores (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	overall_score NUMERIC(5, 2) NOT NULL, 
	total_xp INTEGER NOT NULL, 
	completed_lessons_count INTEGER NOT NULL, 
	quizzes_attempted_count INTEGER NOT NULL, 
	first_attempt_accuracy NUMERIC(5, 2) NOT NULL, 
	practice_accuracy NUMERIC(5, 2) NOT NULL, 
	history_points JSON NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_knowledge_scores_user_id ON learn_knowledge_scores (user_id);

CREATE TABLE IF NOT EXISTS learn_quizzes (
	id SERIAL NOT NULL, 
	slug VARCHAR(120) NOT NULL, 
	quiz_type VARCHAR(32) NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	difficulty VARCHAR(32) NOT NULL, 
	title_en VARCHAR(220) NOT NULL, 
	title_hi VARCHAR(220) NOT NULL, 
	title_gu VARCHAR(220) NOT NULL, 
	time_limit_seconds INTEGER, 
	article_id INTEGER, 
	source_version_ref VARCHAR(255), 
	review_status VARCHAR(32) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_learn_quizzes_article_id ON learn_quizzes (article_id);

CREATE INDEX IF NOT EXISTS ix_learn_quizzes_quiz_type ON learn_quizzes (quiz_type);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_quizzes_slug ON learn_quizzes (slug);

CREATE INDEX IF NOT EXISTS ix_learn_quizzes_topic_id ON learn_quizzes (topic_id);

CREATE TABLE IF NOT EXISTS learn_saved_calculations (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	calculator_type VARCHAR(64) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	primary_amount NUMERIC(18, 2) NOT NULL, 
	inputs_json JSON NOT NULL, 
	outputs_json JSON NOT NULL, 
	consent_granted BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_learn_saved_calculations_calculator_type ON learn_saved_calculations (calculator_type);

CREATE INDEX IF NOT EXISTS ix_learn_saved_calculations_user_id ON learn_saved_calculations (user_id);

CREATE TABLE IF NOT EXISTS learn_saved_scenarios (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	scenario_type VARCHAR(64) NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	headline_amount NUMERIC(18, 2) NOT NULL, 
	inputs_json JSON NOT NULL, 
	outputs_json JSON NOT NULL, 
	consent_granted BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_learn_saved_scenarios_scenario_type ON learn_saved_scenarios (scenario_type);

CREATE INDEX IF NOT EXISTS ix_learn_saved_scenarios_user_id ON learn_saved_scenarios (user_id);

CREATE TABLE IF NOT EXISTS learn_streaks (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	current_streak INTEGER NOT NULL, 
	longest_streak INTEGER NOT NULL, 
	last_activity_ist_date DATE, 
	leaderboard_opt_in BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_streaks_user_id ON learn_streaks (user_id);

CREATE TABLE IF NOT EXISTS learn_topic_scores (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	first_attempt_total INTEGER NOT NULL, 
	first_attempt_correct INTEGER NOT NULL, 
	practice_total INTEGER NOT NULL, 
	practice_correct INTEGER NOT NULL, 
	first_attempt_accuracy NUMERIC(5, 2) NOT NULL, 
	practice_accuracy NUMERIC(5, 2) NOT NULL, 
	topic_score NUMERIC(5, 2) NOT NULL, 
	is_assessed BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_topic_score UNIQUE (user_id, topic_id)
);

CREATE INDEX IF NOT EXISTS ix_learn_topic_scores_topic_id ON learn_topic_scores (topic_id);

CREATE INDEX IF NOT EXISTS ix_learn_topic_scores_user_id ON learn_topic_scores (user_id);

CREATE TABLE IF NOT EXISTS learn_courses (
	id SERIAL NOT NULL, 
	category_id INTEGER NOT NULL, 
	slug VARCHAR(120) NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	level VARCHAR(32) NOT NULL, 
	title_en VARCHAR(200) NOT NULL, 
	title_hi VARCHAR(200) NOT NULL, 
	title_gu VARCHAR(200) NOT NULL, 
	summary_en TEXT NOT NULL, 
	estimated_minutes INTEGER NOT NULL, 
	review_status VARCHAR(32) NOT NULL, 
	is_published BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(category_id) REFERENCES learn_course_categories (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_courses_category_id ON learn_courses (category_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_courses_slug ON learn_courses (slug);

CREATE INDEX IF NOT EXISTS ix_learn_courses_topic_id ON learn_courses (topic_id);

CREATE TABLE IF NOT EXISTS learn_glossary_translations (
	id SERIAL NOT NULL, 
	glossary_id INTEGER NOT NULL, 
	language VARCHAR(8) NOT NULL, 
	term_localized VARCHAR(160) NOT NULL, 
	definition TEXT NOT NULL, 
	example_text TEXT NOT NULL, 
	review_status VARCHAR(32) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_glossary_lang UNIQUE (glossary_id, language), 
	FOREIGN KEY(glossary_id) REFERENCES learn_glossary (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_glossary_translations_glossary_id ON learn_glossary_translations (glossary_id);

CREATE INDEX IF NOT EXISTS ix_learn_glossary_translations_language ON learn_glossary_translations (language);

CREATE TABLE IF NOT EXISTS learn_questions (
	id SERIAL NOT NULL, 
	quiz_id INTEGER NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	question_type VARCHAR(32) NOT NULL, 
	difficulty VARCHAR(32) NOT NULL, 
	question_order INTEGER NOT NULL, 
	prompt_en TEXT NOT NULL, 
	prompt_hi TEXT NOT NULL, 
	prompt_gu TEXT NOT NULL, 
	explanation_en TEXT NOT NULL, 
	explanation_hi TEXT NOT NULL, 
	explanation_gu TEXT NOT NULL, 
	source_ref VARCHAR(255), 
	related_lesson_slug VARCHAR(120), 
	related_calculator VARCHAR(64), 
	review_status VARCHAR(32) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(quiz_id) REFERENCES learn_quizzes (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_questions_quiz_id ON learn_questions (quiz_id);

CREATE INDEX IF NOT EXISTS ix_learn_questions_topic_id ON learn_questions (topic_id);

CREATE TABLE IF NOT EXISTS learn_quiz_attempts (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	quiz_id INTEGER NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	idempotency_key VARCHAR(120) NOT NULL, 
	is_first_attempt BOOLEAN NOT NULL, 
	is_practice BOOLEAN NOT NULL, 
	total_questions INTEGER NOT NULL, 
	correct_count INTEGER NOT NULL, 
	score_percent NUMERIC(5, 2) NOT NULL, 
	xp_awarded INTEGER NOT NULL, 
	duration_seconds INTEGER, 
	ist_attempt_date DATE NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_quiz_idempotency UNIQUE (user_id, idempotency_key), 
	FOREIGN KEY(quiz_id) REFERENCES learn_quizzes (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_quiz_attempts_ist_attempt_date ON learn_quiz_attempts (ist_attempt_date);

CREATE INDEX IF NOT EXISTS ix_learn_quiz_attempts_quiz_id ON learn_quiz_attempts (quiz_id);

CREATE INDEX IF NOT EXISTS ix_learn_quiz_attempts_topic_id ON learn_quiz_attempts (topic_id);

CREATE INDEX IF NOT EXISTS ix_learn_quiz_attempts_user_id ON learn_quiz_attempts (user_id);

CREATE TABLE IF NOT EXISTS learn_user_achievements (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	achievement_id INTEGER NOT NULL, 
	earned_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_achievement UNIQUE (user_id, achievement_id), 
	FOREIGN KEY(achievement_id) REFERENCES learn_achievements (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_user_achievements_achievement_id ON learn_user_achievements (achievement_id);

CREATE INDEX IF NOT EXISTS ix_learn_user_achievements_user_id ON learn_user_achievements (user_id);

CREATE TABLE IF NOT EXISTS learn_chapters (
	id SERIAL NOT NULL, 
	course_id INTEGER NOT NULL, 
	chapter_order INTEGER NOT NULL, 
	title_en VARCHAR(200) NOT NULL, 
	title_hi VARCHAR(200) NOT NULL, 
	title_gu VARCHAR(200) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(course_id) REFERENCES learn_courses (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_chapters_course_id ON learn_chapters (course_id);

CREATE TABLE IF NOT EXISTS learn_completion_certificates (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	certificate_code VARCHAR(64) NOT NULL, 
	learner_name VARCHAR(150) NOT NULL, 
	issued_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_course_certificate UNIQUE (user_id, course_id), 
	FOREIGN KEY(course_id) REFERENCES learn_courses (id) ON DELETE CASCADE, 
	UNIQUE (certificate_code)
);

CREATE INDEX IF NOT EXISTS ix_learn_completion_certificates_course_id ON learn_completion_certificates (course_id);

CREATE INDEX IF NOT EXISTS ix_learn_completion_certificates_user_id ON learn_completion_certificates (user_id);

CREATE TABLE IF NOT EXISTS learn_question_options (
	id SERIAL NOT NULL, 
	question_id INTEGER NOT NULL, 
	option_order INTEGER NOT NULL, 
	label_en VARCHAR(400) NOT NULL, 
	label_hi VARCHAR(400) NOT NULL, 
	label_gu VARCHAR(400) NOT NULL, 
	is_correct BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(question_id) REFERENCES learn_questions (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_question_options_question_id ON learn_question_options (question_id);

CREATE TABLE IF NOT EXISTS learn_quiz_answers (
	id SERIAL NOT NULL, 
	attempt_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	selected_option_id INTEGER NOT NULL, 
	is_correct BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(attempt_id) REFERENCES learn_quiz_attempts (id) ON DELETE CASCADE, 
	FOREIGN KEY(question_id) REFERENCES learn_questions (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_quiz_answers_attempt_id ON learn_quiz_answers (attempt_id);

CREATE INDEX IF NOT EXISTS ix_learn_quiz_answers_question_id ON learn_quiz_answers (question_id);

CREATE TABLE IF NOT EXISTS learn_lessons (
	id SERIAL NOT NULL, 
	chapter_id INTEGER NOT NULL, 
	slug VARCHAR(120) NOT NULL, 
	topic_id VARCHAR(64) NOT NULL, 
	lesson_order INTEGER NOT NULL, 
	difficulty VARCHAR(32) NOT NULL, 
	reading_minutes INTEGER NOT NULL, 
	related_calculator VARCHAR(64), 
	related_news_article_id INTEGER, 
	review_status VARCHAR(32) NOT NULL, 
	reviewer_notes TEXT, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	is_published BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(chapter_id) REFERENCES learn_chapters (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_lessons_chapter_id ON learn_lessons (chapter_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_learn_lessons_slug ON learn_lessons (slug);

CREATE INDEX IF NOT EXISTS ix_learn_lessons_topic_id ON learn_lessons (topic_id);

CREATE TABLE IF NOT EXISTS learn_lesson_translations (
	id SERIAL NOT NULL, 
	lesson_id INTEGER NOT NULL, 
	language VARCHAR(8) NOT NULL, 
	title VARCHAR(220) NOT NULL, 
	summary TEXT NOT NULL, 
	content_markdown TEXT NOT NULL, 
	indian_example TEXT NOT NULL, 
	key_takeaways JSON NOT NULL, 
	interactive_exercise JSON NOT NULL, 
	review_status VARCHAR(32) NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_lesson_lang UNIQUE (lesson_id, language), 
	FOREIGN KEY(lesson_id) REFERENCES learn_lessons (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_lesson_translations_language ON learn_lesson_translations (language);

CREATE INDEX IF NOT EXISTS ix_learn_lesson_translations_lesson_id ON learn_lesson_translations (lesson_id);

CREATE TABLE IF NOT EXISTS learn_saved_lessons (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	lesson_id INTEGER NOT NULL, 
	note VARCHAR(500), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_saved_lesson UNIQUE (user_id, lesson_id), 
	FOREIGN KEY(lesson_id) REFERENCES learn_lessons (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_saved_lessons_lesson_id ON learn_saved_lessons (lesson_id);

CREATE INDEX IF NOT EXISTS ix_learn_saved_lessons_user_id ON learn_saved_lessons (user_id);

CREATE TABLE IF NOT EXISTS learn_user_progress (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	lesson_id INTEGER NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	progress_percent INTEGER NOT NULL, 
	xp_awarded INTEGER NOT NULL, 
	last_position_seconds INTEGER NOT NULL, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_lesson_progress UNIQUE (user_id, lesson_id), 
	FOREIGN KEY(lesson_id) REFERENCES learn_lessons (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_learn_user_progress_lesson_id ON learn_user_progress (lesson_id);

CREATE INDEX IF NOT EXISTS ix_learn_user_progress_user_id ON learn_user_progress (user_id);

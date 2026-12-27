BEGIN TRANSACTION;
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL, 
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
INSERT INTO "alembic_version" VALUES('bootstrap_6f80c23a34ae');
CREATE TABLE anki_settings (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	push BOOLEAN NOT NULL, 
	pull BOOLEAN NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "anki_settings" VALUES('ankisettings000','users0000000000',0,0,'2026-12-27T09:00:00.000Z');
CREATE TABLE attestations (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	text VARCHAR(5000) NOT NULL, 
	translation VARCHAR(5000) NOT NULL, 
	source_url TEXT NOT NULL, 
	source_title VARCHAR(500) NOT NULL, 
	source_kind VARCHAR(32) NOT NULL, 
	captured_at VARCHAR(24) NOT NULL, 
	photo_ref VARCHAR(500) NOT NULL, 
	photo_region JSON, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE
);
INSERT INTO "attestations" VALUES('attestations000','users0000000000','lexemes00000000','Pica la cebolla.','Chop the onion.','','','conversation','2026-12-27T09:00:00.000Z','',NULL,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',6);
CREATE TABLE beds (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	style_id VARCHAR(120) NOT NULL, 
	seed INTEGER NOT NULL, 
	engine_version VARCHAR(64) NOT NULL, 
	bed_fingerprint VARCHAR(64) NOT NULL, 
	source_loop VARCHAR(15) NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	audio_ref VARCHAR(500) NOT NULL, 
	audio_mime VARCHAR(80) NOT NULL, 
	duration_seconds FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(source_loop) REFERENCES loops (id) ON DELETE CASCADE
);
INSERT INTO "beds" VALUES('beds00000000000','users0000000000','sunlit-acoustic',1,'1.4.0','90c6ad267d159b0e','loops0000000000',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',7,'beds/90c6ad267d159b0e.mp3','audio/mpeg',124.5);
CREATE TABLE clip_settings (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	search_enabled BOOLEAN NOT NULL, 
	self_contained_only BOOLEAN NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "clip_settings" VALUES('clipsettings000','users0000000000',1,0,'2026-12-27T09:00:00.000Z');
CREATE TABLE examples (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	sense VARCHAR(15) NOT NULL, 
	text VARCHAR(5000) NOT NULL, 
	text_lang VARCHAR(35) NOT NULL, 
	translation VARCHAR(5000) NOT NULL, 
	translation_lang VARCHAR(35) NOT NULL, 
	origin VARCHAR(32) NOT NULL, 
	source_attestation VARCHAR(15), 
	model_id VARCHAR(240) NOT NULL, 
	video_ref VARCHAR(500) NOT NULL, 
	video_title VARCHAR(500) NOT NULL, 
	video_channel VARCHAR(500) NOT NULL, 
	video_start INTEGER NOT NULL, 
	video_end INTEGER NOT NULL, 
	clip_ref VARCHAR(120) NOT NULL, 
	image_ref VARCHAR(500) NOT NULL, 
	emotion VARCHAR(300) NOT NULL, 
	note VARCHAR(2000) NOT NULL, 
	matched_form VARCHAR(240) NOT NULL, 
	matched_translation_form VARCHAR(240) NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(sense) REFERENCES senses (id) ON DELETE CASCADE, 
	FOREIGN KEY(source_attestation) REFERENCES attestations (id)
);
INSERT INTO "examples" VALUES('examples0000000','users0000000000','senses000000000','Pica la cebolla.','es','Chop the onion.','en','attestation','attestations000','','','','',0,0,'','','','','Pica','Chop',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',14);
CREATE TABLE image_prompts (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	sense VARCHAR(15), 
	prompt VARCHAR(10000) NOT NULL, 
	style_id VARCHAR(120) NOT NULL, 
	seed INTEGER NOT NULL, 
	model_id VARCHAR(240) NOT NULL, 
	prompt_version VARCHAR(128) NOT NULL, 
	image_ref VARCHAR(500) NOT NULL, 
	image_model_id VARCHAR(240) NOT NULL, 
	example VARCHAR(15), 
	attempts INTEGER NOT NULL, 
	failure_reason VARCHAR(500) NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE, 
	FOREIGN KEY(sense) REFERENCES senses (id) ON DELETE CASCADE, 
	FOREIGN KEY(example) REFERENCES examples (id)
);
INSERT INTO "image_prompts" VALUES('imageprompts000','users0000000000','lexemes00000000','senses000000000','a chopped onion','flat',7,'stub-model','v1','es/picar-1.webp','stub-painter','examples0000000',1,'',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',17);
CREATE TABLE image_settings (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	draw_enabled BOOLEAN NOT NULL, 
	styles_off JSON NOT NULL, 
	boost_variety BOOLEAN NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	story_continuity VARCHAR(16) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "image_settings" VALUES('imagesettings00','users0000000000',1,'[]',1,'2026-12-27T09:00:00.000Z','all');
CREATE TABLE jobs (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	parent VARCHAR(15), 
	kind VARCHAR(40) NOT NULL, 
	subject_kind VARCHAR(20) NOT NULL, 
	subject_id VARCHAR(64) NOT NULL, 
	input JSON NOT NULL, 
	state VARCHAR(12) NOT NULL, 
	"trigger" VARCHAR(12) NOT NULL, 
	steps JSON NOT NULL, 
	rerun JSON NOT NULL, 
	cancel_requested BOOLEAN NOT NULL, 
	dismissed BOOLEAN NOT NULL, 
	error VARCHAR(40), 
	message VARCHAR(500), 
	not_before VARCHAR(24) NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	started_at VARCHAR(24), 
	finished_at VARCHAR(24), 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(parent) REFERENCES jobs (id) ON DELETE CASCADE
);
INSERT INTO "jobs" VALUES('jobs00000000000','users0000000000',NULL,'enrich','lexeme','lexemes00000000','{}','done','save','[]','{}',0,0,NULL,NULL,'','2026-12-27T09:00:00.000Z',NULL,'2026-12-27T09:00:00.000Z');
CREATE TABLE lexemes (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	vocabulary VARCHAR(15) NOT NULL, 
	language VARCHAR(35) NOT NULL, 
	headword VARCHAR(240) NOT NULL, 
	lemma VARCHAR(240) NOT NULL, 
	reading VARCHAR(240) NOT NULL, 
	ipa VARCHAR(240) NOT NULL, 
	pos VARCHAR(32) NOT NULL, 
	gender VARCHAR(32) NOT NULL, 
	register VARCHAR(32) NOT NULL, 
	dialect VARCHAR(35) NOT NULL, 
	emoji VARCHAR(32) NOT NULL, 
	topics JSON NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	short_gloss VARCHAR(500) NOT NULL, 
	primary_gloss VARCHAR(240) NOT NULL, 
	emotion VARCHAR(300) NOT NULL, 
	notes JSON NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(vocabulary) REFERENCES vocabularies (id) ON DELETE CASCADE
);
INSERT INTO "lexemes" VALUES('lexemes00000000','users0000000000','vocabularies000','es','picar','picar','','','verb','','neutral','','','["topics000000000"]','active','to chop','','','["Regular."]',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',3);
CREATE TABLE loop_cues (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	loop VARCHAR(15) NOT NULL, 
	cue_order INTEGER NOT NULL, 
	cue_group INTEGER NOT NULL, 
	kind VARCHAR(32) NOT NULL, 
	section VARCHAR(16) NOT NULL, 
	loop_item VARCHAR(15), 
	side VARCHAR(16) NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	language VARCHAR(35) NOT NULL, 
	text VARCHAR(600) NOT NULL, 
	take INTEGER NOT NULL, 
	start_seconds FLOAT NOT NULL, 
	end_seconds FLOAT NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(loop) REFERENCES loops (id) ON DELETE CASCADE, 
	FOREIGN KEY(loop_item) REFERENCES loop_items (id) ON DELETE CASCADE
);
INSERT INTO "loop_cues" VALUES('loopcues0000000','users0000000000','loops0000000000',0,0,'word','main','loopitems000000','source','source','es','picar',0,8.8,9.6,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',15);
CREATE TABLE loop_items (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	loop VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	item_order INTEGER NOT NULL, 
	source_text VARCHAR(240) NOT NULL, 
	target_text VARCHAR(240) NOT NULL, 
	emotion VARCHAR(300) NOT NULL, 
	start_seconds FLOAT NOT NULL, 
	source_reveal_seconds FLOAT, 
	target_reveal_seconds FLOAT, 
	end_seconds FLOAT NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(loop) REFERENCES loops (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE
);
INSERT INTO "loop_items" VALUES('loopitems000000','users0000000000','loops0000000000','lexemes00000000',0,'picar','to chop','',8.8,NULL,NULL,44.1,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',8);
CREATE TABLE loop_scripts (
	loop VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	format VARCHAR(64) NOT NULL, 
	script JSON NOT NULL, 
	written_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (loop), 
	FOREIGN KEY(loop) REFERENCES loops (id) ON DELETE CASCADE, 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "loop_scripts" VALUES('loops0000000000','users0000000000','classic','{"groups": []}','2026-12-27T09:00:00.000Z');
CREATE TABLE loops (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	vocabulary VARCHAR(15) NOT NULL, 
	language VARCHAR(35) NOT NULL, 
	style_id VARCHAR(120) NOT NULL, 
	seed INTEGER NOT NULL, 
	engine_version VARCHAR(64) NOT NULL, 
	bed_fingerprint VARCHAR(64) NOT NULL, 
	format VARCHAR(64) NOT NULL, 
	switches JSON NOT NULL, 
	fallback_from VARCHAR(64) NOT NULL, 
	audio_ref VARCHAR(500) NOT NULL, 
	audio_mime VARCHAR(80) NOT NULL, 
	duration_seconds FLOAT NOT NULL, 
	loop_order INTEGER NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	starred BOOLEAN NOT NULL, 
	archived BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(vocabulary) REFERENCES vocabularies (id) ON DELETE CASCADE
);
INSERT INTO "loops" VALUES('loops0000000000','users0000000000','vocabularies000','es','sunlit-acoustic',1,'1.4.0','90c6ad267d159b0e','classic','{}','','loops/es/90c6ad267d159b0e.mp3','audio/mpeg',124.5,0,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',4,0,0);
CREATE TABLE model_selection (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	chains JSON NOT NULL, 
	check_answers BOOLEAN NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "model_selection" VALUES('modelselection0','users0000000000','{}',1,'2026-12-27T09:00:00.000Z');
CREATE TABLE model_usage (
	day VARCHAR(10) NOT NULL, 
	provider VARCHAR(40) NOT NULL, 
	model TEXT NOT NULL, 
	kind VARCHAR(8) NOT NULL, 
	calls INTEGER NOT NULL, 
	succeeded INTEGER NOT NULL, 
	failures JSON NOT NULL, 
	seconds FLOAT NOT NULL, 
	input_tokens BIGINT NOT NULL, 
	output_tokens BIGINT NOT NULL, 
	characters BIGINT NOT NULL, 
	pictures INTEGER NOT NULL, 
	photos INTEGER NOT NULL, 
	cost_usd FLOAT, 
	last_failure TEXT, 
	last_reason VARCHAR(16), 
	last_failure_at VARCHAR(24), 
	PRIMARY KEY (day, provider, model, kind)
);
INSERT INTO "model_usage" VALUES('2026-12-27','gemini','gemini-flash-lite-latest','text',2,2,'{}',0.0,0,0,0,0,0,NULL,NULL,NULL,NULL);
CREATE TABLE plays (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	loop VARCHAR(15), 
	story VARCHAR(15), 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(loop) REFERENCES loops (id) ON DELETE CASCADE, 
	FOREIGN KEY(story) REFERENCES stories (id) ON DELETE CASCADE
);
INSERT INTO "plays" VALUES('plays0000000000','users0000000000','loops0000000000',NULL,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',9);
CREATE TABLE prompt_rules (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	rules VARCHAR(4000) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "prompt_rules" VALUES('promptrules0000','users0000000000','Prefer Argentine usage.','2026-12-27T09:00:00.000Z');
CREATE TABLE pronunciation_settings (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	pregenerate JSON NOT NULL, 
	delivery JSON NOT NULL, 
	voices JSON NOT NULL, 
	guide_voices JSON NOT NULL, 
	first_voices JSON NOT NULL, 
	guide_first_voices JSON NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "pronunciation_settings" VALUES('pronunciationse','users0000000000','{}','{}','{}','{}','{}','{}','2026-12-27T09:00:00.000Z');
CREATE TABLE pronunciations (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	target_kind VARCHAR(16) NOT NULL, 
	target_id VARCHAR(15) NOT NULL, 
	text VARCHAR(5000) NOT NULL, 
	lang VARCHAR(35) NOT NULL, 
	emotion VARCHAR(300) NOT NULL, 
	audio_ref VARCHAR(500) NOT NULL, 
	audio_mime VARCHAR(80) NOT NULL, 
	provider_id VARCHAR(80) NOT NULL, 
	model_id VARCHAR(240) NOT NULL, 
	voice VARCHAR(120) NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE
);
INSERT INTO "pronunciations" VALUES('pronunciations0','users0000000000','lexemes00000000','lexeme','lexemes00000000','picar','es','','pronunciations/es/picar.ogg','audio/ogg','gemini','stub-voice','Kore',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',10);
CREATE TABLE providers (
	id VARCHAR(40) NOT NULL, 
	family VARCHAR(40) NOT NULL, 
	label VARCHAR(80) NOT NULL, 
	position INTEGER NOT NULL, 
	settings JSON NOT NULL, 
	models JSON NOT NULL, 
	extra JSON NOT NULL, 
	"check" JSON, 
	checked_at VARCHAR(24), 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id)
);
INSERT INTO "providers" VALUES('gemini','gemini-api','Gemini',0,'{}','{"text": ["gemini-flash-lite-latest"]}','{}',NULL,NULL,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z');
CREATE TABLE reviews (
	owner VARCHAR(15) NOT NULL, 
	system VARCHAR(80) NOT NULL, 
	review_id BIGINT NOT NULL, 
	card_id BIGINT NOT NULL, 
	note_id BIGINT NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	sense VARCHAR(15), 
	card_type VARCHAR(32) NOT NULL, 
	reviewed_at VARCHAR(24) NOT NULL, 
	kind VARCHAR(16) NOT NULL, 
	button INTEGER NOT NULL, 
	interval_days FLOAT NOT NULL, 
	last_interval_days FLOAT NOT NULL, 
	duration_ms INTEGER NOT NULL, 
	received_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (owner, system, review_id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE, 
	FOREIGN KEY(sense) REFERENCES senses (id) ON DELETE CASCADE
);
INSERT INTO "reviews" VALUES('users0000000000','anki',1700000000002,1700000000001,17,'lexemes00000000','senses000000000','recognition','2026-12-27T09:00:00.000Z','review',3,4.0,1.0,5200,'2026-12-27T09:00:00.000Z');
CREATE TABLE schedule_settings (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	hour INTEGER NOT NULL, 
	steps JSON NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "schedule_settings" VALUES('schedulesetting','users0000000000',2,'{}','2026-12-27T09:00:00.000Z');
CREATE TABLE senses (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	definition VARCHAR(2000) NOT NULL, 
	definition_lang VARCHAR(35) NOT NULL, 
	glosses JSON NOT NULL, 
	domain VARCHAR(120) NOT NULL, 
	emoji VARCHAR(32) NOT NULL, 
	sense_order INTEGER NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE
);
INSERT INTO "senses" VALUES('senses000000000','users0000000000','lexemes00000000','Cortar en trozos pequeños.','es','[{"lang": "en", "terms": ["to chop"]}]','','',0,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',11);
CREATE TABLE stories (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	vocabulary VARCHAR(15) NOT NULL, 
	language VARCHAR(35) NOT NULL, 
	type_id VARCHAR(64) NOT NULL, 
	style_id VARCHAR(120) NOT NULL, 
	title VARCHAR(240) NOT NULL, 
	title_translation VARCHAR(240) NOT NULL, 
	emoji VARCHAR(16) NOT NULL, 
	model_id VARCHAR(120) NOT NULL, 
	story_order INTEGER NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	guidance TEXT NOT NULL, 
	parts INTEGER NOT NULL, 
	starred BOOLEAN NOT NULL, 
	archived BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(vocabulary) REFERENCES vocabularies (id) ON DELETE CASCADE
);
INSERT INTO "stories" VALUES('stories00000000','users0000000000','vocabularies000','es','funny','comic-book','La cebolla','The onion','🧅','stub-model',0,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',5,'',4,0,0);
CREATE TABLE story_parts (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	story VARCHAR(15) NOT NULL, 
	part_order INTEGER NOT NULL, 
	heading VARCHAR(240) NOT NULL, 
	heading_translation VARCHAR(240) NOT NULL, 
	text TEXT NOT NULL, 
	translation TEXT NOT NULL, 
	image_prompt TEXT NOT NULL, 
	image_ref VARCHAR(500) NOT NULL, 
	image_model_id VARCHAR(120) NOT NULL, 
	attempts INTEGER NOT NULL, 
	failure_reason VARCHAR(500) NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	audio_provider_id VARCHAR(120) NOT NULL, 
	audio_model_id VARCHAR(120) NOT NULL, 
	audio_voice VARCHAR(120) NOT NULL, 
	audio_segments JSON NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(story) REFERENCES stories (id) ON DELETE CASCADE
);
INSERT INTO "story_parts" VALUES('storyparts00000','users0000000000','stories00000000',0,'En la cocina','In the kitchen','Ana pica la cebolla y llora.','Ana chops the onion and cries.','a kitchen','','',0,'',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',12,'','','','[]');
CREATE TABLE story_words (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	story VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	word_order INTEGER NOT NULL, 
	source_text VARCHAR(240) NOT NULL, 
	forms JSON NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	translation_forms JSON NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(story) REFERENCES stories (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE
);
INSERT INTO "story_words" VALUES('storywords00000','users0000000000','stories00000000','lexemes00000000',0,'picar','["pica"]',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',13,'["chops"]');
CREATE TABLE study_states (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	lexeme VARCHAR(15) NOT NULL, 
	sense VARCHAR(15), 
	system VARCHAR(80) NOT NULL, 
	note_id INTEGER NOT NULL, 
	card_ids JSON NOT NULL, 
	reps INTEGER NOT NULL, 
	lapses INTEGER NOT NULL, 
	stability FLOAT NOT NULL, 
	difficulty FLOAT NOT NULL, 
	retrievability FLOAT NOT NULL, 
	last_review VARCHAR(24) NOT NULL, 
	synced_at VARCHAR(24) NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(lexeme) REFERENCES lexemes (id) ON DELETE CASCADE, 
	FOREIGN KEY(sense) REFERENCES senses (id) ON DELETE CASCADE
);
INSERT INTO "study_states" VALUES('studystates0000','users0000000000','lexemes00000000','senses000000000','anki',17,'[1700000000001]',3,0,4.5,0.0,0.0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z',0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',16);
CREATE TABLE sync_state (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	sequence INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "sync_state" VALUES('syncstate000000','users0000000000',17);
CREATE TABLE topics (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	icon VARCHAR(120) NOT NULL, 
	topic_order INTEGER NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "topics" VALUES('topics000000000','users0000000000','Food','',0,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',1);
CREATE TABLE users (
	id VARCHAR(15) NOT NULL, 
	email TEXT NOT NULL, 
	password_hash TEXT NOT NULL, 
	token_key TEXT NOT NULL, 
	verified BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	updated_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id)
);
INSERT INTO "users" VALUES('users0000000000','owner@acervo.example.com','not-a-hash','not-a-key',1,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z');
CREATE TABLE vocabularies (
	id VARCHAR(15) NOT NULL, 
	owner VARCHAR(15) NOT NULL, 
	language VARCHAR(35) NOT NULL, 
	definition_lang VARCHAR(35) NOT NULL, 
	gloss_langs JSON NOT NULL, 
	notes_lang VARCHAR(35) NOT NULL, 
	display_name VARCHAR(120) NOT NULL, 
	flag VARCHAR(32) NOT NULL, 
	region VARCHAR(8) NOT NULL, 
	level VARCHAR(2) NOT NULL, 
	learner_note VARCHAR(1000) NOT NULL, 
	vocab_order INTEGER NOT NULL, 
	deleted BOOLEAN NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	edited_at VARCHAR(24) NOT NULL, 
	edited_by VARCHAR(32) NOT NULL, 
	revision INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);
INSERT INTO "vocabularies" VALUES('vocabularies000','users0000000000','es','es','["en"]','en','Spanish','🇪🇸','','','',0,0,'2026-12-27T09:00:00.000Z','2026-12-27T09:00:00.000Z','device000000001',2);
CREATE UNIQUE INDEX idx_users_email ON users (email);
CREATE UNIQUE INDEX idx_sync_state_owner ON sync_state (owner);
CREATE UNIQUE INDEX idx_model_selection_owner ON model_selection (owner);
CREATE UNIQUE INDEX idx_image_settings_owner ON image_settings (owner);
CREATE UNIQUE INDEX idx_pronunciation_settings_owner ON pronunciation_settings (owner);
CREATE UNIQUE INDEX idx_clip_settings_owner ON clip_settings (owner);
CREATE UNIQUE INDEX idx_prompt_rules_owner ON prompt_rules (owner);
CREATE UNIQUE INDEX idx_schedule_settings_owner ON schedule_settings (owner);
CREATE UNIQUE INDEX idx_anki_settings_owner ON anki_settings (owner);
CREATE UNIQUE INDEX idx_jobs_open_enrich ON jobs (owner, subject_id) WHERE kind = 'enrich' AND state IN ('queued', 'running');
CREATE INDEX idx_jobs_parent ON jobs (parent);
CREATE INDEX idx_jobs_owner_state ON jobs (owner, state);
CREATE INDEX idx_vocabularies_owner_language ON vocabularies (owner, language);
CREATE INDEX idx_vocabularies_owner_revision ON vocabularies (owner, revision);
CREATE INDEX idx_topics_owner_name ON topics (owner, name);
CREATE INDEX idx_topics_owner_revision ON topics (owner, revision);
CREATE INDEX idx_lexemes_owner_vocabulary_headword ON lexemes (owner, vocabulary, headword);
CREATE INDEX idx_lexemes_owner_revision ON lexemes (owner, revision);
CREATE INDEX idx_loops_owner_vocabulary_order ON loops (owner, vocabulary, loop_order);
CREATE INDEX idx_loops_owner_revision ON loops (owner, revision);
CREATE INDEX idx_stories_owner_vocabulary_order ON stories (owner, vocabulary, story_order);
CREATE INDEX idx_stories_owner_revision ON stories (owner, revision);
CREATE INDEX idx_senses_owner_revision ON senses (owner, revision);
CREATE INDEX idx_senses_owner_lexeme_order ON senses (owner, lexeme, sense_order);
CREATE INDEX idx_attestations_owner_lexeme ON attestations (owner, lexeme);
CREATE INDEX idx_attestations_owner_revision ON attestations (owner, revision);
CREATE INDEX idx_pronunciations_owner_revision ON pronunciations (owner, revision);
CREATE INDEX idx_pronunciations_owner_lexeme ON pronunciations (owner, lexeme);
CREATE INDEX idx_loop_items_owner_lexeme ON loop_items (owner, lexeme);
CREATE INDEX idx_loop_items_owner_loop_order ON loop_items (owner, loop, item_order);
CREATE INDEX idx_loop_items_owner_revision ON loop_items (owner, revision);
CREATE INDEX idx_beds_owner_revision ON beds (owner, revision);
CREATE INDEX idx_plays_owner_revision ON plays (owner, revision);
CREATE INDEX idx_story_parts_owner_revision ON story_parts (owner, revision);
CREATE INDEX idx_story_parts_owner_story_order ON story_parts (owner, story, part_order);
CREATE INDEX idx_story_words_owner_lexeme ON story_words (owner, lexeme);
CREATE INDEX idx_story_words_owner_revision ON story_words (owner, revision);
CREATE INDEX idx_story_words_owner_story_order ON story_words (owner, story, word_order);
CREATE INDEX idx_examples_owner_revision ON examples (owner, revision);
CREATE INDEX idx_examples_owner_attestation ON examples (owner, source_attestation);
CREATE INDEX idx_examples_owner_sense ON examples (owner, sense);
CREATE INDEX idx_study_states_owner_lexeme_system ON study_states (owner, lexeme, system);
CREATE INDEX idx_study_states_owner_revision ON study_states (owner, revision);
CREATE INDEX idx_reviews_owner_lexeme ON reviews (owner, lexeme);
CREATE INDEX idx_reviews_owner_reviewed_at ON reviews (owner, reviewed_at);
CREATE INDEX idx_loop_cues_owner_revision ON loop_cues (owner, revision);
CREATE INDEX idx_loop_cues_owner_loop_order ON loop_cues (owner, loop, cue_order);
CREATE INDEX idx_image_prompts_owner_revision ON image_prompts (owner, revision);
CREATE INDEX idx_image_prompts_owner_lexeme ON image_prompts (owner, lexeme);
CREATE INDEX idx_image_prompts_owner_sense ON image_prompts (owner, sense);
COMMIT;

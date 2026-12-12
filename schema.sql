CREATE TABLE IF NOT EXISTS persistence (
    id           INT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind         TEXT     NOT NULL,
    user_id      BIGINT,
    chat_id      BIGINT,
    conversation_name TEXT,
    data         json     NOT NULL,
    -- NULLS NOT DISTINCT so that two rows with same NULL will conflict
    CONSTRAINT kind_ids_key UNIQUE NULLS NOT DISTINCT (kind, user_id, chat_id, conversation_name)
);

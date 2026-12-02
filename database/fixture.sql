CREATE TABLE authors (
    id BIGINT PRIMARY KEY,
    username VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
) ENGINE=InnoDB;

CREATE TABLE chirps (
    id BIGINT PRIMARY KEY,
    text VARCHAR(255) NOT NULL,
    author_id BIGINT NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    KEY chirps_author_id (author_id),
    CONSTRAINT chirps_author_fk FOREIGN KEY (author_id) REFERENCES authors (id)
) ENGINE=InnoDB;

START TRANSACTION;
INSERT INTO authors (id, username, created_at, updated_at)
WITH RECURSIVE ids (id) AS (
    SELECT 1 UNION ALL SELECT id + 1 FROM ids WHERE id < 10
)
SELECT id, CONCAT('author', id), '2026-01-01 00:00:00', '2026-01-01 00:00:00' FROM ids;

INSERT INTO chirps (id, text, author_id, created_at, updated_at)
WITH RECURSIVE ids (id) AS (
    SELECT 1 UNION ALL SELECT id + 1 FROM ids WHERE id < 200
)
SELECT id, CONCAT('Chirp ', id), MOD(id - 1, 10) + 1, '2026-01-01 00:00:00', '2026-01-01 00:00:00' FROM ids;
COMMIT;

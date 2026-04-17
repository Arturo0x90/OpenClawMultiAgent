CREATE TABLE IF NOT EXISTS department (
    id   INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS agent (
    id            INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(255) NOT NULL UNIQUE,
    description   TEXT,
    department_id INT,
    FOREIGN KEY (department_id) REFERENCES department(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS context (
    id         INT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS context_entry (
    id         INT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    context_id INT      NOT NULL,
    agent_id   INT      NOT NULL,
    content    TEXT     NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (context_id) REFERENCES context(id) ON DELETE CASCADE,
    FOREIGN KEY (agent_id)   REFERENCES agent(id)   ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS task (
    id                INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    description       TEXT         NOT NULL,
    status            ENUM('pending', 'in_progress', 'done') NOT NULL DEFAULT 'pending',
    creator_agent_id  INT,
    assignee_agent_id INT          NOT NULL,
    parent_task_id    INT,
    context_id        INT,
    created_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at      DATETIME,
    FOREIGN KEY (creator_agent_id)  REFERENCES agent(id)   ON DELETE SET NULL,
    FOREIGN KEY (assignee_agent_id) REFERENCES agent(id)   ON DELETE CASCADE,
    FOREIGN KEY (parent_task_id)    REFERENCES task(id)    ON DELETE CASCADE,
    FOREIGN KEY (context_id)        REFERENCES context(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS information (
    id           INT  NOT NULL AUTO_INCREMENT PRIMARY KEY,
    task_id      INT  NOT NULL UNIQUE,
    content      TEXT NOT NULL,
    content_type VARCHAR(50) NOT NULL DEFAULT 'text',
    FOREIGN KEY (task_id) REFERENCES task(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS agent_contact (
    agent_id         INT NOT NULL,
    contact_agent_id INT NOT NULL,
    PRIMARY KEY (agent_id, contact_agent_id),
    FOREIGN KEY (agent_id)         REFERENCES agent(id) ON DELETE CASCADE,
    FOREIGN KEY (contact_agent_id) REFERENCES agent(id) ON DELETE CASCADE,
    CHECK (agent_id != contact_agent_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Reporte final de tareas legacy (raiz, sin padre). Solo una por tarea.
CREATE TABLE IF NOT EXISTS task_report (
    id         INT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    task_id    INT      NOT NULL UNIQUE,
    agent_id   INT      NOT NULL,
    content    TEXT     NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id)  REFERENCES task(id)  ON DELETE CASCADE,
    FOREIGN KEY (agent_id) REFERENCES agent(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

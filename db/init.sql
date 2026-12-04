-- TaskHolder: создание трёх баз и таблиц
CREATE DATABASE users_db;
CREATE DATABASE tasks_db;
CREATE DATABASE notifications_db;

\c users_db
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('manager','developer')),
    created_at TIMESTAMPTZ DEFAULT now()
);
INSERT INTO users (name, role) VALUES
 ('Алиса (менеджер)', 'manager'),
 ('Боб (разработчик)', 'developer'),
 ('Кэрол (разработчик)', 'developer');

\c tasks_db
CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    owner_id INT,
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE tasks (
    id SERIAL PRIMARY KEY,
    project_id INT REFERENCES projects(id),
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    deadline DATE,
    assignee_id INT,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE attachments (
    id SERIAL PRIMARY KEY,
    task_id INT REFERENCES tasks(id),
    filename TEXT NOT NULL,
    uploaded_by INT,
    uploaded_at TIMESTAMPTZ DEFAULT now()
);

\c notifications_db
CREATE TABLE notifications (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL,
    text TEXT NOT NULL,
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT now()
);

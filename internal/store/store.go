package store

import (
	"context"
	"database/sql"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	_ "modernc.org/sqlite"
)

type Puppy struct {
	ID            int64     `json:"id"`
	Name          string    `json:"name"`
	Age           string    `json:"age"`
	Size          string    `json:"size"`
	Weight        string    `json:"weight"`
	BreedGroup    string    `json:"breed_group"`
	Temperament   string    `json:"temperament"`
	FirstPhotoURL string    `json:"first_photo_url"`
	UpdatedAt     time.Time `json:"updated_at"`
}

type Store struct {
	db *sql.DB
}

func Open(path string) (*Store, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, fmt.Errorf("create database directory: %w", err)
	}
	db, err := sql.Open("sqlite", path)
	if err != nil {
		return nil, fmt.Errorf("open SQLite: %w", err)
	}
	db.SetMaxOpenConns(1)

	const schema = `
CREATE TABLE IF NOT EXISTS puppies (
    breed_key TEXT PRIMARY KEY,
    id INTEGER NOT NULL,
    name TEXT NOT NULL,
    age TEXT NOT NULL DEFAULT 'n/a',
    size TEXT NOT NULL DEFAULT 'n/a',
    weight TEXT NOT NULL DEFAULT 'n/a',
    breed_group TEXT NOT NULL DEFAULT 'n/a',
    temperament TEXT NOT NULL DEFAULT 'n/a',
    first_photo_url TEXT NOT NULL DEFAULT 'n/a',
    updated_at TEXT NOT NULL
);`
	if _, err := db.Exec(schema); err != nil {
		_ = db.Close()
		return nil, fmt.Errorf("create puppies table: %w", err)
	}

	return &Store{db: db}, nil
}

func (s *Store) Close() error {
	return s.db.Close()
}

func (s *Store) Upsert(ctx context.Context, puppies []Puppy) error {
	if len(puppies) == 0 {
		return fmt.Errorf("refusing to upsert an empty Dog API response")
	}

	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("begin breed upsert: %w", err)
	}
	defer tx.Rollback()

	const query = `
INSERT INTO puppies (
    breed_key, id, name, age, size, weight, breed_group,
    temperament, first_photo_url, updated_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(breed_key) DO UPDATE SET
    id = excluded.id,
    name = excluded.name,
    age = excluded.age,
    size = excluded.size,
    weight = excluded.weight,
    breed_group = excluded.breed_group,
    temperament = excluded.temperament,
    first_photo_url = excluded.first_photo_url,
    updated_at = excluded.updated_at`

	now := time.Now().UTC().Format(time.RFC3339Nano)
	for _, puppy := range puppies {
		key := normalizeBreedName(puppy.Name)
		if key == "" {
			continue
		}
		if _, err := tx.ExecContext(
			ctx, query, key, puppy.ID, puppy.Name, puppy.Age, puppy.Size,
			puppy.Weight, puppy.BreedGroup, puppy.Temperament,
			puppy.FirstPhotoURL, now,
		); err != nil {
			return fmt.Errorf("upsert breed %q: %w", puppy.Name, err)
		}
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit breed upsert: %w", err)
	}
	return nil
}

func (s *Store) List(ctx context.Context) ([]Puppy, error) {
	rows, err := s.db.QueryContext(ctx, `
SELECT id, name, age, size, weight, breed_group,
       temperament, first_photo_url, updated_at
FROM puppies
ORDER BY name COLLATE NOCASE`)
	if err != nil {
		return nil, fmt.Errorf("list breeds: %w", err)
	}
	defer rows.Close()

	puppies := make([]Puppy, 0)
	for rows.Next() {
		var puppy Puppy
		var updatedAt string
		if err := rows.Scan(
			&puppy.ID, &puppy.Name, &puppy.Age, &puppy.Size, &puppy.Weight,
			&puppy.BreedGroup, &puppy.Temperament, &puppy.FirstPhotoURL, &updatedAt,
		); err != nil {
			return nil, fmt.Errorf("read breed row: %w", err)
		}
		puppy.UpdatedAt, err = time.Parse(time.RFC3339Nano, updatedAt)
		if err != nil {
			return nil, fmt.Errorf("parse breed update time: %w", err)
		}
		puppies = append(puppies, puppy)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("iterate breed rows: %w", err)
	}
	return puppies, nil
}

func normalizeBreedName(name string) string {
	return strings.ToLower(strings.TrimSpace(name))
}

package store

import (
	"context"
	"database/sql"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"

	_ "modernc.org/sqlite"
)

var lifespanNumbers = regexp.MustCompile(`\d+(?:\.\d+)?`)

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
    updated_at TEXT NOT NULL,
    lifespan_min REAL,
    lifespan_max REAL
);`
	if _, err := db.Exec(schema); err != nil {
		_ = db.Close()
		return nil, fmt.Errorf("create puppies table: %w", err)
	}
	if err := migrateLifespan(db); err != nil {
		_ = db.Close()
		return nil, err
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
    temperament, first_photo_url, updated_at, lifespan_min, lifespan_max
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(breed_key) DO UPDATE SET
    id = excluded.id,
    name = excluded.name,
    age = excluded.age,
    size = excluded.size,
    weight = excluded.weight,
    breed_group = excluded.breed_group,
    temperament = excluded.temperament,
    first_photo_url = excluded.first_photo_url,
    updated_at = excluded.updated_at,
    lifespan_min = excluded.lifespan_min,
    lifespan_max = excluded.lifespan_max`

	now := time.Now().UTC().Format(time.RFC3339Nano)
	for _, puppy := range puppies {
		key := normalizeBreedName(puppy.Name)
		if key == "" {
			continue
		}
		var lifeMin, lifeMax any
		if min, max, ok := parseLifespan(puppy.Age); ok {
			lifeMin, lifeMax = min, max
		}
		if _, err := tx.ExecContext(
			ctx, query, key, puppy.ID, puppy.Name, puppy.Age, puppy.Size,
			puppy.Weight, puppy.BreedGroup, puppy.Temperament,
			puppy.FirstPhotoURL, now, lifeMin, lifeMax,
		); err != nil {
			return fmt.Errorf("upsert breed %q: %w", puppy.Name, err)
		}
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit breed upsert: %w", err)
	}
	return nil
}

type BreedQuery struct {
	Name       string
	Size       string
	BreedGroup string
	Text       string
	MinLife    float64
	MaxLife    float64
	HasMin     bool
	HasMax     bool
	Limit      int
	Offset     int
}

type BreedFilters struct {
	Sizes       []string
	BreedGroups []string
	LifespanMin float64
	LifespanMax float64
	HasLifespan bool
}

func (s *Store) Search(ctx context.Context, query BreedQuery) ([]Puppy, int, error) {
	where, args := breedWhere(query)

	var total int
	if err := s.db.QueryRowContext(ctx, "SELECT COUNT(*) FROM puppies"+where, args...).Scan(&total); err != nil {
		return nil, 0, fmt.Errorf("count breeds: %w", err)
	}

	listArgs := make([]any, 0, len(args)+2)
	listArgs = append(listArgs, args...)
	listArgs = append(listArgs, query.Limit, query.Offset)
	rows, err := s.db.QueryContext(ctx, `
SELECT id, name, age, size, weight, breed_group,
       temperament, first_photo_url, updated_at
FROM puppies`+where+`
ORDER BY name COLLATE NOCASE, id
LIMIT ? OFFSET ?`, listArgs...)
	if err != nil {
		return nil, 0, fmt.Errorf("search breeds: %w", err)
	}
	defer rows.Close()

	puppies, err := scanPuppies(rows)
	if err != nil {
		return nil, 0, err
	}
	return puppies, total, nil
}

func (s *Store) Filters(ctx context.Context) (BreedFilters, error) {
	filters := BreedFilters{Sizes: []string{}, BreedGroups: []string{}}
	sizes, err := distinctValues(ctx, s.db, "size")
	if err != nil {
		return filters, err
	}
	groups, err := distinctValues(ctx, s.db, "breed_group")
	if err != nil {
		return filters, err
	}
	filters.Sizes = sizes
	filters.BreedGroups = groups

	var minLife, maxLife sql.NullFloat64
	err = s.db.QueryRowContext(ctx, `
SELECT MIN(lifespan_min), MAX(lifespan_max)
FROM puppies
WHERE lifespan_min IS NOT NULL AND lifespan_max IS NOT NULL`).Scan(&minLife, &maxLife)
	if err != nil {
		return filters, fmt.Errorf("read lifespan bounds: %w", err)
	}
	if minLife.Valid && maxLife.Valid {
		filters.LifespanMin = minLife.Float64
		filters.LifespanMax = maxLife.Float64
		filters.HasLifespan = true
	}
	return filters, nil
}

func breedWhere(query BreedQuery) (string, []any) {
	clauses := make([]string, 0, 6)
	args := make([]any, 0, 8)
	if query.Name != "" {
		clauses = append(clauses, "instr(lower(name), lower(?)) > 0")
		args = append(args, query.Name)
	}
	if query.Size != "" {
		clauses = append(clauses, "lower(size) = lower(?)")
		args = append(args, query.Size)
	}
	if query.BreedGroup != "" {
		clauses = append(clauses, "instr(lower(breed_group), lower(?)) > 0")
		args = append(args, query.BreedGroup)
	}
	if query.Text != "" {
		clauses = append(clauses, "(instr(lower(name), lower(?)) > 0 OR instr(lower(breed_group), lower(?)) > 0)")
		args = append(args, query.Text, query.Text)
	}
	if query.HasMin || query.HasMax {
		clauses = append(clauses, "lifespan_min IS NOT NULL AND lifespan_max IS NOT NULL")
		if query.HasMin {
			clauses = append(clauses, "lifespan_max >= ?")
			args = append(args, query.MinLife)
		}
		if query.HasMax {
			clauses = append(clauses, "lifespan_min <= ?")
			args = append(args, query.MaxLife)
		}
	}
	if len(clauses) == 0 {
		return "", args
	}
	return " WHERE " + strings.Join(clauses, " AND "), args
}

func distinctValues(ctx context.Context, db *sql.DB, column string) ([]string, error) {
	switch column {
	case "size", "breed_group":
	default:
		return nil, fmt.Errorf("unsupported breed column %q", column)
	}
	rows, err := db.QueryContext(ctx, fmt.Sprintf(`
SELECT DISTINCT %s
FROM puppies
WHERE %s <> '' AND %s <> 'n/a'
ORDER BY %s COLLATE NOCASE`, column, column, column, column))
	if err != nil {
		return nil, fmt.Errorf("list %s values: %w", column, err)
	}
	defer rows.Close()

	values := make([]string, 0)
	for rows.Next() {
		var value string
		if err := rows.Scan(&value); err != nil {
			return nil, fmt.Errorf("read %s value: %w", column, err)
		}
		values = append(values, value)
	}
	return values, rows.Err()
}

func scanPuppies(rows *sql.Rows) ([]Puppy, error) {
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
		parsed, err := time.Parse(time.RFC3339Nano, updatedAt)
		if err != nil {
			return nil, fmt.Errorf("parse breed update time: %w", err)
		}
		puppy.UpdatedAt = parsed
		puppies = append(puppies, puppy)
	}
	return puppies, rows.Err()
}

func migrateLifespan(db *sql.DB) error {
	rows, err := db.Query(`PRAGMA table_info(puppies)`)
	if err != nil {
		return fmt.Errorf("read puppies columns: %w", err)
	}
	hasLifespan := false
	for rows.Next() {
		var cid int
		var name, columnType string
		var notNull, pk int
		var defaultValue any
		if err := rows.Scan(&cid, &name, &columnType, &notNull, &defaultValue, &pk); err != nil {
			_ = rows.Close()
			return err
		}
		if name == "lifespan_min" {
			hasLifespan = true
		}
	}
	_ = rows.Close()
	if !hasLifespan {
		if _, err := db.Exec(`ALTER TABLE puppies ADD COLUMN lifespan_min REAL`); err != nil {
			return fmt.Errorf("add lifespan_min: %w", err)
		}
		if _, err := db.Exec(`ALTER TABLE puppies ADD COLUMN lifespan_max REAL`); err != nil {
			return fmt.Errorf("add lifespan_max: %w", err)
		}
	}
	return backfillLifespan(db)
}

func backfillLifespan(db *sql.DB) error {
	rows, err := db.Query(`SELECT breed_key, age FROM puppies WHERE lifespan_min IS NULL`)
	if err != nil {
		return err
	}
	type pending struct {
		key string
		min float64
		max float64
	}
	updates := make([]pending, 0)
	for rows.Next() {
		var key, age string
		if err := rows.Scan(&key, &age); err != nil {
			_ = rows.Close()
			return err
		}
		if min, max, ok := parseLifespan(age); ok {
			updates = append(updates, pending{key: key, min: min, max: max})
		}
	}
	_ = rows.Close()
	if len(updates) == 0 {
		return nil
	}
	tx, err := db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	for _, u := range updates {
		if _, err := tx.Exec(`UPDATE puppies SET lifespan_min = ?, lifespan_max = ? WHERE breed_key = ?`, u.min, u.max, u.key); err != nil {
			return err
		}
	}
	return tx.Commit()
}

func parseLifespan(value string) (float64, float64, bool) {
	values := lifespanNumbers.FindAllString(value, -1)
	if len(values) == 0 {
		return 0, 0, false
	}
	minimum, err := strconv.ParseFloat(values[0], 64)
	if err != nil {
		return 0, 0, false
	}
	maximum := minimum
	if len(values) > 1 {
		maximum, err = strconv.ParseFloat(values[1], 64)
		if err != nil {
			return 0, 0, false
		}
	}
	if minimum > maximum {
		minimum, maximum = maximum, minimum
	}
	return minimum, maximum, true
}

func normalizeBreedName(name string) string {
	return strings.ToLower(strings.TrimSpace(name))
}

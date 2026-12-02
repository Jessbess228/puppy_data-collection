package store

import (
	"context"
	"path/filepath"
	"testing"
)

func TestSearchReturnsOnePage(t *testing.T) {
	database := openTestStore(t)
	if err := database.Upsert(context.Background(), []Puppy{
		{ID: 1, Name: "Akita", Age: "10 - 14", Size: "Large"},
		{ID: 2, Name: "Beagle", Age: "12 - 15", Size: "Medium"},
		{ID: 3, Name: "Collie", Age: "12 - 14", Size: "Large"},
	}); err != nil {
		t.Fatal(err)
	}

	page, count, err := database.Search(context.Background(), BreedQuery{Limit: 2, Offset: 0})
	if err != nil || count != 3 || len(page) != 2 {
		t.Fatalf("first page = %+v count %d err %v", page, count, err)
	}

	page, count, err = database.Search(context.Background(), BreedQuery{Limit: 2, Offset: 2})
	if err != nil || count != 3 || len(page) != 1 || page[0].Name != "Collie" {
		t.Fatalf("second page = %+v count %d err %v", page, count, err)
	}
}

func openTestStore(t *testing.T) *Store {
	t.Helper()
	database, err := Open(filepath.Join(t.TempDir(), "puppies.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = database.Close() })
	return database
}

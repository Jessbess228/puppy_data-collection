package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"puppy-data-collection/internal/config"
	"puppy-data-collection/internal/dogapi"
	"puppy-data-collection/internal/store"
	"puppy-data-collection/internal/web"
)

func main() {
	cfg := config.Load()
	//  one-process plan inspo: handle("GET /puppies", handlePuppyApp)
	//								^^
	// 						puppies.startApp()

	//  handle("POST /events", handleEvents)
	//								^^
	//	from package events		events.Send()
	database, err := store.Open(cfg.DatabasePath)
	if err != nil {
		log.Fatalf("open SQLite database: %v", err)
	}
	defer database.Close()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	client := dogapi.NewClient(cfg.DogAPIBaseURL, cfg.APIKey)
	go refreshBreeds(ctx, database, client)

	server := &http.Server{
		Addr:              cfg.HTTPAddress,
		Handler:           web.NewHandler(database, cfg.CORSOrigins),
		ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	go func() {
		<-ctx.Done()
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		if err := server.Shutdown(shutdownCtx); err != nil {
			log.Printf("HTTP server shutdown: %v", err)
		}
	}()

	log.Printf("Puppy API listening at http://localhost%s", cfg.HTTPAddress)
	log.Printf("SQLite database: %s", cfg.DatabasePath)
	if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		log.Fatalf("HTTP server: %v", err)
	}
}

func refreshBreeds(ctx context.Context, database *store.Store, client *dogapi.Client) {
	syncBreeds := func() {
		count, err := client.Sync(ctx, database)
		if err != nil {
			log.Printf("Dog API refresh failed; keeping existing SQLite rows: %v", err)
			return
		}
		log.Printf("Synced %d Dog API breed profiles", count)
	}

	syncBreeds()
	// interval for query to api
	ticker := time.NewTicker(72 * time.Hour)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			syncBreeds()
		}
	}
}

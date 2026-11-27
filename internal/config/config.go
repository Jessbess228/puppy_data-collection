package config

import (
	"bufio"
	"log"
	"os"
	"strings"
)

type Config struct {
	HTTPAddress   string
	DatabasePath  string
	DogAPIBaseURL string
	APIKey        string
	CORSOrigins   []string
}

func Load() Config {
	loadDotEnv(".env")

	return Config{
		HTTPAddress:   envOr("HTTP_ADDR", ":8080"),
		DatabasePath:  envOr("DB_PATH", "data_files/puppies.db"),
		DogAPIBaseURL: envOr("DOG_API_BASE_URL", "https://api.thedogapi.com/v1"),
		APIKey:        strings.TrimSpace(os.Getenv("THE_DOG_API_KEY")),
		CORSOrigins: splitOrigins(envOr(
			"CORS_ALLOWED_ORIGINS",
			"http://localhost:5173,http://127.0.0.1:5173",
		)),
	}
}

func envOr(key, fallback string) string {
	if value := strings.TrimSpace(os.Getenv(key)); value != "" {
		return value
	}
	return fallback
}

func splitOrigins(raw string) []string {
	var origins []string
	for _, origin := range strings.Split(raw, ",") {
		origin = strings.TrimSpace(origin)
		if origin != "" {
			origins = append(origins, origin)
		}
	}
	return origins
}

func loadDotEnv(path string) {
	file, err := os.Open(path)
	if err != nil {
		return
	}
	defer file.Close()

	scanner := bufio.NewScanner(file)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		key, value, found := strings.Cut(line, "=")
		if !found {
			continue
		}
		key = strings.TrimSpace(key)
		value = strings.TrimSpace(value)
		if len(value) >= 2 && (value[0] == '"' && value[len(value)-1] == '"' ||
			value[0] == '\'' && value[len(value)-1] == '\'') {
			value = value[1 : len(value)-1]
		}
		if key == "" {
			continue
		}
		if _, exists := os.LookupEnv(key); !exists {
			if err := os.Setenv(key, value); err != nil {
				log.Printf("load .env variable %q: %v", key, err)
			}
		}
	}
	if err := scanner.Err(); err != nil {
		log.Printf("read %s: %v", path, err)
	}
}

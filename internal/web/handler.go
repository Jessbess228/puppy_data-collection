package web

import (
	"encoding/json"
	"log"
	"math"
	"net/http"
	"regexp"
	"sort"
	"strconv"
	"strings"

	"puppy-data-collection/internal/store"
)

var lifespanNumbers = regexp.MustCompile(`\d+(?:\.\d+)?`)

type Handler struct {
	database    *store.Store
	corsOrigins map[string]struct{}
}

func NewHandler(database *store.Store, corsOrigins []string) http.Handler {
	allowed := make(map[string]struct{}, len(corsOrigins))
	for _, origin := range corsOrigins {
		allowed[strings.TrimSpace(origin)] = struct{}{}
	}
	handler := &Handler{database: database, corsOrigins: allowed}

	mux := http.NewServeMux()
	mux.HandleFunc("/api/puppies/", handler.puppies)
	return handler.cors(mux)
}

func (h *Handler) puppies(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "method not allowed"})
		return
	}

	switch r.URL.Path {
	case "/api/puppies/":
		h.list(w, r)
	case "/api/puppies/filters/":
		h.filters(w, r)
	default:
		writeJSON(w, http.StatusNotFound, map[string]string{"error": "not found"})
	}
}

func (h *Handler) list(w http.ResponseWriter, r *http.Request) {
	puppies, err := h.database.List(r.Context())
	if err != nil {
		log.Printf("load puppy data: %v", err)
		writeJSON(w, http.StatusInternalServerError, map[string]string{"error": "could not load puppy data"})
		return
	}

	params := r.URL.Query()
	name := strings.TrimSpace(params.Get("name"))
	size := strings.TrimSpace(params.Get("size"))
	group := strings.TrimSpace(params.Get("breed_group"))
	query := strings.TrimSpace(params.Get("q"))
	minLife, hasMin := parseOptionalFloat(params.Get("min_lifespan"))
	maxLife, hasMax := parseOptionalFloat(params.Get("max_lifespan"))
	if hasMin && hasMax && minLife > maxLife {
		minLife, maxLife = maxLife, minLife
	}
	low, high := math.Inf(-1), math.Inf(1)
	if hasMin {
		low = minLife
	}
	if hasMax {
		high = maxLife
	}

	results := make([]store.Puppy, 0, len(puppies))
	for _, puppy := range puppies {
		if name != "" && !containsFold(puppy.Name, name) {
			continue
		}
		if size != "" && !strings.EqualFold(puppy.Size, size) {
			continue
		}
		if group != "" && !containsFold(puppy.BreedGroup, group) {
			continue
		}
		if query != "" && !containsFold(puppy.Name, query) &&
			!containsFold(puppy.BreedGroup, query) {
			continue
		}
		if hasMin || hasMax {
			minimum, maximum, ok := parseLifespan(puppy.Age)
			if !ok || minimum > high || maximum < low {
				continue
			}
		}
		results = append(results, puppy)
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"count":   len(results),
		"results": results,
	})
}

func (h *Handler) filters(w http.ResponseWriter, r *http.Request) {
	puppies, err := h.database.List(r.Context())
	if err != nil {
		log.Printf("load puppy filters: %v", err)
		writeJSON(w, http.StatusInternalServerError, map[string]string{"error": "could not load puppy filters"})
		return
	}

	sizeSet, groupSet := map[string]struct{}{}, map[string]struct{}{}
	minLife, maxLife := math.Inf(1), math.Inf(-1)
	for _, puppy := range puppies {
		if puppy.Size != "" && puppy.Size != "n/a" {
			sizeSet[puppy.Size] = struct{}{}
		}
		if puppy.BreedGroup != "" && puppy.BreedGroup != "n/a" {
			groupSet[puppy.BreedGroup] = struct{}{}
		}
		if low, high, ok := parseLifespan(puppy.Age); ok {
			minLife = math.Min(minLife, low)
			maxLife = math.Max(maxLife, high)
		}
	}

	lifeMin, lifeMax := 0, 20
	if !math.IsInf(minLife, 1) {
		lifeMin, lifeMax = int(minLife), int(maxLife)
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"sizes":        sortedValues(sizeSet),
		"breed_groups": sortedValues(groupSet),
		"lifespan_min": lifeMin,
		"lifespan_max": lifeMax,
	})
}

func (h *Handler) cors(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		origin := r.Header.Get("Origin")
		if origin != "" {
			if _, allowed := h.corsOrigins[origin]; !allowed {
				if r.Method == http.MethodOptions {
					http.Error(w, "origin not allowed", http.StatusForbidden)
					return
				}
				next.ServeHTTP(w, r)
				return
			}
			w.Header().Set("Access-Control-Allow-Origin", origin)
			w.Header().Set("Access-Control-Allow-Methods", "GET, OPTIONS")
			w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
			w.Header().Add("Vary", "Origin")
		}
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		next.ServeHTTP(w, r)
	})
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

func parseOptionalFloat(value string) (float64, bool) {
	if strings.TrimSpace(value) == "" {
		return 0, false
	}
	number, err := strconv.ParseFloat(value, 64)
	return number, err == nil
}

func containsFold(value, query string) bool {
	return strings.Contains(strings.ToLower(value), strings.ToLower(query))
}

func sortedValues(values map[string]struct{}) []string {
	result := make([]string, 0, len(values))
	for value := range values {
		result = append(result, value)
	}
	sort.Strings(result)
	return result
}

func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(value); err != nil {
		log.Printf("write JSON response: %v", err)
	}
}

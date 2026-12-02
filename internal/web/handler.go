package web

import (
	"encoding/json"
	"log"
	"net/http"
	"strconv"
	"strings"

	"puppy-data-collection/internal/store"
)

const (
	defaultPageSize = 12
	maxPageSize     = 48
)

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
	params := r.URL.Query()
	page, err := parseNonNegativeInt(params.Get("page"))
	if err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid page"})
		return
	}
	pageSize, err := parsePageSize(params.Get("page_size"))
	if err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid page_size"})
		return
	}
	minLife, hasMin := parseOptionalFloat(params.Get("min_lifespan"))
	maxLife, hasMax := parseOptionalFloat(params.Get("max_lifespan"))
	if hasMin && hasMax && minLife > maxLife {
		minLife, maxLife = maxLife, minLife
	}

	results, count, err := h.database.Search(r.Context(), store.BreedQuery{
		Name:       strings.TrimSpace(params.Get("name")),
		Size:       strings.TrimSpace(params.Get("size")),
		BreedGroup: strings.TrimSpace(params.Get("breed_group")),
		Text:       strings.TrimSpace(params.Get("q")),
		MinLife:    minLife,
		MaxLife:    maxLife,
		HasMin:     hasMin,
		HasMax:     hasMax,
		Limit:      pageSize,
		Offset:     page * pageSize,
	})
	if err != nil {
		log.Printf("load puppy data: %v", err)
		writeJSON(w, http.StatusInternalServerError, map[string]string{"error": "could not load puppy data"})
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"count":     count,
		"page":      page,
		"page_size": pageSize,
		"results":   results,
	})
}

func (h *Handler) filters(w http.ResponseWriter, r *http.Request) {
	filters, err := h.database.Filters(r.Context())
	if err != nil {
		log.Printf("load puppy filters: %v", err)
		writeJSON(w, http.StatusInternalServerError, map[string]string{"error": "could not load puppy filters"})
		return
	}

	lifeMin, lifeMax := 0, 20
	if filters.HasLifespan {
		lifeMin, lifeMax = int(filters.LifespanMin), int(filters.LifespanMax)
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"sizes":        filters.Sizes,
		"breed_groups": filters.BreedGroups,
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

func parseNonNegativeInt(value string) (int, error) {
	value = strings.TrimSpace(value)
	if value == "" {
		return 0, nil
	}
	number, err := strconv.Atoi(value)
	if err != nil || number < 0 {
		return 0, strconv.ErrSyntax
	}
	return number, nil
}

func parsePageSize(value string) (int, error) {
	value = strings.TrimSpace(value)
	if value == "" {
		return defaultPageSize, nil
	}
	size, err := strconv.Atoi(value)
	if err != nil || size < 1 {
		return 0, strconv.ErrSyntax
	}
	if size > maxPageSize {
		size = maxPageSize
	}
	return size, nil
}

func parseOptionalFloat(value string) (float64, bool) {
	if strings.TrimSpace(value) == "" {
		return 0, false
	}
	number, err := strconv.ParseFloat(value, 64)
	return number, err == nil
}

func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(value); err != nil {
		log.Printf("write JSON response: %v", err)
	}
}

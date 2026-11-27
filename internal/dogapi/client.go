package dogapi

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"regexp"
	"strconv"
	"strings"
	"time"

	"puppy-data-collection/internal/store"
)

const pageSize = 100

var numbers = regexp.MustCompile(`\d+(?:\.\d+)?`)

type Client struct {
	baseURL string
	apiKey  string
	http    *http.Client
}

type breed struct {
	ID               json.RawMessage `json:"id"`
	Name             string          `json:"name"`
	LifeSpan         string          `json:"life_span"`
	Weight           localizedValue  `json:"weight"`
	BreedGroup       string          `json:"breed_group"`
	Origin           string          `json:"origin"`
	Temperament      string          `json:"temperament"`
	ReferenceImageID string          `json:"reference_image_id"`
	Image            struct {
		URL string `json:"url"`
	} `json:"image"`
}

type localizedValue struct {
	Metric string `json:"metric"`
}

func NewClient(baseURL, apiKey string) *Client {
	return &Client{
		baseURL: strings.TrimRight(baseURL, "/"),
		apiKey:  strings.TrimSpace(apiKey),
		http:    &http.Client{Timeout: 30 * time.Second},
	}
}

func (c *Client) Sync(ctx context.Context, database *store.Store) (int, error) {
	breeds, err := c.fetchAll(ctx)
	if err != nil {
		return 0, err
	}
	puppies := make([]store.Puppy, 0, len(breeds))
	for _, item := range breeds {
		id, err := parseID(item.ID)
		if err != nil || id <= 0 || strings.TrimSpace(item.Name) == "" {
			continue
		}
		group := strings.TrimSpace(item.BreedGroup)
		if group == "" {
			group = strings.TrimSpace(item.Origin)
		}
		puppies = append(puppies, store.Puppy{
			ID:            id,
			Name:          strings.TrimSpace(item.Name),
			Age:           display(item.LifeSpan),
			Size:          sizeFromMetric(item.Weight.Metric),
			Weight:        weightFromMetric(item.Weight.Metric),
			BreedGroup:    display(group),
			Temperament:   display(item.Temperament),
			FirstPhotoURL: photoURL(item),
		})
	}
	if len(puppies) == 0 {
		return 0, fmt.Errorf("The Dog API returned no usable breed profiles")
	}
	if err := database.Upsert(ctx, puppies); err != nil {
		return 0, err
	}
	return len(puppies), nil
}

func parseID(raw json.RawMessage) (int64, error) {
	var id int64
	if err := json.Unmarshal(raw, &id); err == nil {
		return id, nil
	}
	var value string
	if err := json.Unmarshal(raw, &value); err != nil {
		return 0, fmt.Errorf("breed id is neither a number nor a numeric string")
	}
	id, err := strconv.ParseInt(strings.TrimSpace(value), 10, 64)
	if err != nil {
		return 0, fmt.Errorf("breed id %q is not an integer", value)
	}
	return id, nil
}

func (c *Client) fetchAll(ctx context.Context) ([]breed, error) {
	if c.apiKey == "" {
		return nil, fmt.Errorf("THE_DOG_API_KEY is empty")
	}

	var all []breed
	for page := 0; ; page++ {
		endpoint, err := url.Parse(c.baseURL + "/breeds")
		if err != nil {
			return nil, fmt.Errorf("build Dog API URL: %w", err)
		}
		query := endpoint.Query()
		query.Set("limit", strconv.Itoa(pageSize))
		query.Set("page", strconv.Itoa(page))
		endpoint.RawQuery = query.Encode()

		request, err := http.NewRequestWithContext(ctx, http.MethodGet, endpoint.String(), nil)
		if err != nil {
			return nil, fmt.Errorf("create Dog API request: %w", err)
		}
		request.Header.Set("x-api-key", c.apiKey)
		response, err := c.http.Do(request)
		if err != nil {
			return nil, fmt.Errorf("request Dog API page %d: %w", page, err)
		}
		if response.StatusCode != http.StatusOK {
			response.Body.Close()
			return nil, fmt.Errorf("Dog API page %d returned HTTP %s", page, response.Status)
		}
		var batch []breed
		decodeErr := json.NewDecoder(response.Body).Decode(&batch)
		closeErr := response.Body.Close()
		if decodeErr != nil {
			return nil, fmt.Errorf("decode Dog API page %d: %w", page, decodeErr)
		}
		if closeErr != nil {
			return nil, fmt.Errorf("close Dog API response page %d: %w", page, closeErr)
		}
		all = append(all, batch...)
		if len(batch) < pageSize {
			break
		}
	}
	return all, nil
}

func display(value string) string {
	if strings.TrimSpace(value) == "" {
		return "n/a"
	}
	return strings.TrimSpace(value)
}

func weightFromMetric(metric string) string {
	if strings.TrimSpace(metric) == "" {
		return "n/a"
	}
	return strings.TrimSpace(metric) + " kg"
}

func photoURL(item breed) string {
	if strings.TrimSpace(item.Image.URL) != "" {
		return strings.TrimSpace(item.Image.URL)
	}
	if strings.TrimSpace(item.ReferenceImageID) != "" {
		return "https://cdn2.thedogapi.com/images/" +
			url.PathEscape(item.ReferenceImageID) + ".jpg"
	}
	return "n/a"
}

func sizeFromMetric(metric string) string {
	values := numbers.FindAllString(metric, -1)
	if len(values) == 0 {
		return "n/a"
	}
	maxWeight := 0.0
	for _, raw := range values {
		value, err := strconv.ParseFloat(raw, 64)
		if err != nil {
			continue
		}
		if value > maxWeight {
			maxWeight = value
		}
	}
	switch {
	case maxWeight <= 10:
		return "Small"
	case maxWeight <= 25:
		return "Medium"
	case maxWeight <= 40:
		return "Large"
	default:
		return "XLarge"
	}
}

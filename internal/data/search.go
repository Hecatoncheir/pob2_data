package data

import (
	"encoding/json"
	"fmt"
	"maps"
	"slices"
	"strings"
)

const DefaultLimit = 10

func validatePage(offset, limit int) error {
	if offset < 0 || limit < 0 || limit > 100 {
		return fmt.Errorf("смещение должно быть неотрицательным, размер страницы — от 1 до 100")
	}
	return nil
}

func inPage(pos, offset, limit int) bool {
	return pos >= offset && (limit == 0 || pos-offset < limit)
}

func nextPage(total, offset, size int) int {
	if size > 0 && offset+size < total {
		return offset + size
	}
	return 0
}

func matches(filter, id string, values ...json.RawMessage) bool {
	if filter == "" || strings.Contains(strings.ToLower(id), filter) {
		return true
	}
	for _, raw := range values {
		if strings.Contains(strings.ToLower(string(raw)), filter) {
			return true
		}
	}
	return false
}

type SearchOptions struct {
	Section string `json:"section,omitempty" jsonschema:"Раздел из списка индексов"`
	Query   string `json:"query,omitempty" jsonschema:"Подстрока названия, ID или описания без учёта регистра"`
	ID      string `json:"id,omitempty" jsonschema:"Точное значение ID GGG"`
	Offset  int    `json:"offset,omitempty" jsonschema:"Число пропускаемых совпадений"`
	Limit   int    `json:"limit,omitempty" jsonschema:"Размер страницы от 1 до 100"`
}

type entry struct {
	Section string          `json:"section"`
	ID      string          `json:"id"`
	Data    json.RawMessage `json:"data"`
}

type SearchReport struct {
	Version    version `json:"version"`
	Total      int     `json:"total"`
	NextOffset int     `json:"nextOffset,omitempty"`
	Entries    []entry `json:"entries"`
}

func (r *SearchReport) collect(name string, items rows, opts SearchOptions) {
	filter := strings.ToLower(strings.TrimSpace(opts.Query))
	for _, id := range slices.Sorted(maps.Keys(items)) {
		if opts.ID != "" && id != opts.ID {
			continue
		}
		if !matches(filter, id, items[id]) {
			continue
		}
		if inPage(r.Total, opts.Offset, opts.Limit) {
			r.Entries = append(r.Entries, entry{name, id, items[id]})
		}
		r.Total++
	}
}

func Search(dir string, opts SearchOptions) (SearchReport, error) {
	r := SearchReport{Entries: []entry{}}
	if err := validatePage(opts.Offset, opts.Limit); err != nil {
		return r, err
	}
	if opts.Limit == 0 {
		opts.Limit = DefaultLimit
	}
	idx, err := readIndex(dir)
	if err != nil {
		return r, err
	}
	r.Version = idx.Version
	if _, exists := idx.Sections[opts.Section]; opts.Section != "" && !exists {
		return r, fmt.Errorf("раздел %q отсутствует в индексе", opts.Section)
	}
	for _, name := range slices.Sorted(maps.Keys(idx.Sections)) {
		if opts.Section != "" && opts.Section != name {
			continue
		}
		items, err := idx.read(dir, name)
		if err != nil {
			return r, err
		}
		r.collect(name, items, opts)
	}
	r.NextOffset = nextPage(r.Total, opts.Offset, len(r.Entries))
	return r, nil
}

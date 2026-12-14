package data

import (
	"cmp"
	"fmt"
	"regexp"
	"slices"
	"strings"
)

// Шаблон группирует однотипные строки для проверки новой лиги.
// Расчёт использует исходный текст вместе с его знаками и числами.
var effectValue = regexp.MustCompile(`[0-9]+(?:[.][0-9]+)?`)

type EffectOptions struct {
	Query  string `json:"query,omitempty"`
	Offset int    `json:"offset,omitempty"`
	Limit  int    `json:"limit,omitempty"`
}

type EffectEntry struct {
	Pattern string `json:"pattern"`
	Count   int    `json:"count"`
	Example string `json:"example"`
	ID      string `json:"id"`
}

type EffectPage struct {
	Version    string        `json:"version"`
	Total      int           `json:"total"`
	NextOffset int           `json:"nextOffset,omitempty"`
	Rows       []EffectEntry `json:"rows"`
}

type effectIndex map[string]EffectEntry

func (m effectIndex) add(p Passive) {
	for _, line := range p.Lines {
		key := effectValue.ReplaceAllString(line, "#")
		entry := m[key]
		if entry.Count == 0 || p.ID < entry.ID || p.ID == entry.ID && line < entry.Example {
			entry.Pattern, entry.Example, entry.ID = key, line, p.ID
		}
		entry.Count++
		m[key] = entry
	}
}

func (g *Graph) effectIndex() effectIndex {
	m := effectIndex{}
	for _, v := range g.Nodes {
		m.add(v.Passive)
	}
	for _, class := range g.Classes {
		for _, v := range class.Overrides {
			m.add(v)
		}
		for _, branch := range class.Branches {
			for _, v := range branch.Overrides {
				m.add(v)
			}
		}
	}
	return m
}

func (m effectIndex) matches(query string) []EffectEntry {
	query = strings.ToLower(strings.TrimSpace(query))
	rows := []EffectEntry{}
	for _, v := range m {
		if strings.Contains(strings.ToLower(v.Pattern), query) {
			rows = append(rows, v)
		}
	}
	slices.SortFunc(rows, func(a, b EffectEntry) int {
		return cmp.Or(cmp.Compare(b.Count, a.Count), cmp.Compare(a.Pattern, b.Pattern))
	})
	return rows
}

func Effects(dir string, opts EffectOptions) (EffectPage, error) {
	if err := validatePage(opts.Offset, opts.Limit); err != nil {
		return EffectPage{}, err
	}
	if opts.Limit == 0 {
		opts.Limit = DefaultLimit
	}
	graph, err := readTree(dir, "engine/native/tree.json.gz")
	if err != nil {
		return EffectPage{}, fmt.Errorf("свойства дерева: %w", err)
	}
	rows := graph.effectIndex().matches(opts.Query)
	start := min(opts.Offset, len(rows))
	page := rows[start:min(start+opts.Limit, len(rows))]
	return EffectPage{graph.Version, len(rows), nextPage(len(rows), start, len(page)), page}, nil
}

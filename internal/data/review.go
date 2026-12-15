package data

import (
	"cmp"
	"encoding/json"
	"fmt"
	"slices"
)

type Candidate struct {
	Kind    string `json:"kind"`
	Key     string `json:"key"`
	Example string `json:"example"`
}

type ReviewPage struct {
	From       version        `json:"from"`
	To         version        `json:"to"`
	Skipped    []string       `json:"skipped,omitempty"`
	Counts     map[string]int `json:"counts"`
	Total      int            `json:"total"`
	NextOffset int            `json:"nextOffset,omitempty"`
	Entries    []Candidate    `json:"entries"`
}

// Сравниваем словарь обеих лиг целиком. Новый ID узла с прежним свойством
// или изменение числа в строке не создаёт новую формулу.
type vocabulary map[[2]string]string

func (v vocabulary) record(kind, key, id string) {
	pair := [2]string{kind, key}
	if v[pair] == "" || id < v[pair] {
		v[pair] = id
	}
}

func (v vocabulary) passive(section, id string, raw json.RawMessage) error {
	var node struct {
		Lines   []string
		Passive struct{ Lines []string }
	}
	if err := json.Unmarshal(raw, &node); err != nil {
		return err
	}
	lines := node.Lines
	if section == "nodes" {
		lines = node.Passive.Lines
	}
	for _, line := range lines {
		v.record("passive", effectValue.ReplaceAllString(line, "#"), id)
	}
	return nil
}

func (v vocabulary) action(id string, value any) {
	switch val := value.(type) {
	case []any:
		for _, sub := range val {
			v.action(id, sub)
		}
	case map[string]any:
		v.properties(id, val)
		for _, sub := range val {
			v.action(id, sub)
		}
	}
}

func (v vocabulary) properties(id string, part map[string]any) {
	for _, key := range []string{"stats", "quality"} {
		fields, _ := part[key].(map[string]any)
		for name := range fields {
			v.record(key, name, id)
		}
	}
	flags, _ := part["flags"].([]any)
	for _, flag := range flags {
		if key, ok := flag.(string); ok {
			v.record("flags", key, id)
		}
	}
}

func (v vocabulary) gem(id string, raw json.RawMessage) error {
	var gem struct{ Actions []any }
	if err := json.Unmarshal(raw, &gem); err != nil {
		return err
	}
	v.action(id, gem.Actions)
	return nil
}

func (v vocabulary) collect(section string, items rows) error {
	for id, raw := range items {
		var err error
		if section == "gems" {
			err = v.gem(id, raw)
		} else {
			err = v.passive(section, id, raw)
		}
		if err != nil {
			return fmt.Errorf("%s/%s: %w", section, id, err)
		}
	}
	return nil
}

func (r *ReviewPage) add(kind, key, example string) {
	r.Counts[kind]++
	r.Entries = append(r.Entries, Candidate{kind, key, example})
}

func (r *ReviewPage) compare(a, b vocabulary) {
	for key, id := range b {
		if _, ok := a[key]; !ok {
			r.add(key[0], key[1], id)
		}
	}
}

func (r *ReviewPage) page(offset, limit int) {
	slices.SortFunc(r.Entries, func(a, b Candidate) int {
		return cmp.Or(cmp.Compare(a.Kind, b.Kind), cmp.Compare(a.Key, b.Key))
	})
	r.Total = len(r.Entries)
	start := min(offset, r.Total)
	if limit == 0 {
		limit = DefaultLimit
	}
	r.Entries = r.Entries[start:min(start+limit, r.Total)]
	r.NextOffset = nextPage(r.Total, start, len(r.Entries))
}

func (r *ReviewPage) rules(before, after rows) {
	for id, next := range after {
		if changeKind(before[id], next) != "" {
			r.add("rule", id, id)
		}
	}
	for id := range before {
		if after[id] == nil {
			r.add("removedRule", id, id)
		}
	}
}

func Review(from, to string, offset, limit int) (ReviewPage, error) {
	r := ReviewPage{Counts: map[string]int{}, Entries: []Candidate{}}
	if err := validatePage(offset, limit); err != nil {
		return r, err
	}
	a, err := readIndex(from)
	if err != nil {
		return r, err
	}
	b, err := readIndex(to)
	if err != nil {
		return r, err
	}
	r.From, r.To = a.Version, b.Version
	left, right := vocabulary{}, vocabulary{}
	for _, name := range []string{"nodes", "overrides", "gems", "rules"} {
		if (name == "gems" || name == "rules") && (a.Version.Client == "" || b.Version.Client == "") {
			r.Skipped = append(r.Skipped, name)
			continue
		}
		before, err := a.read(from, name)
		if err != nil {
			return r, err
		}
		after, err := b.read(to, name)
		if err != nil {
			return r, err
		}
		if name == "rules" {
			r.rules(before, after)
			continue
		}
		if err := left.collect(name, before); err != nil {
			return r, err
		}
		if err := right.collect(name, after); err != nil {
			return r, err
		}
	}
	r.compare(left, right)
	r.page(offset, limit)
	return r, nil
}

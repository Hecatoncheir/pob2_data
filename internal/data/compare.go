package data

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"path/filepath"
	"slices"
	"strings"
)

var shared = []string{"ascendancies", "classes", "nodes", "overrides"}
var extra = []string{"gems", "items", "monsters", "rules", "texts"}

type rows map[string]json.RawMessage

func readInside(dir, name string) ([]byte, error) {
	root, err := os.OpenRoot(dir)
	if err != nil {
		return nil, err
	}
	defer root.Close()
	return root.ReadFile(name)
}

func readIndex(dir string) (index, error) {
	var v index
	raw, err := readInside(dir, "index.json")
	if err != nil {
		return v, err
	}
	if err = json.Unmarshal(raw, &v); err != nil {
		return v, err
	}
	expected := shared
	if v.Version.Client != "" {
		expected = slices.Concat(shared, extra)
		if _, ok := v.Sections["monsters"]; !ok && v.SHA256["monsters"] == "" {
			// Старые полные снимки не содержали справочника противников.
			expected = slices.DeleteFunc(expected, func(s string) bool { return s == "monsters" })
		}
		slices.Sort(expected)
	}
	if v.Version.Tree == "" || !slices.Equal(slices.Sorted(maps.Keys(v.Sections)), expected) {
		return v, fmt.Errorf("неполный индекс %s", dir)
	}
	return v, nil
}

func (v index) read(dir, name string) (rows, error) {
	path := filepath.Join(dir, name+".jsonl")
	raw, err := readInside(dir, name+".jsonl")
	if err != nil {
		return nil, err
	}
	if fmt.Sprintf("%x", sha256.Sum256(raw)) != v.SHA256[name] {
		return nil, fmt.Errorf("не совпала SHA-256 %s", path)
	}
	result := rows{}
	scan := bufio.NewScanner(bytes.NewReader(raw))
	scan.Buffer(nil, 8<<20)
	last := ""
	for scan.Scan() {
		var r row
		if err = json.Unmarshal(scan.Bytes(), &r); err != nil {
			return nil, err
		}
		if r.ID <= last || r.Data == nil {
			return nil, fmt.Errorf("нарушен порядок или формат записи в %s", path)
		}
		result[r.ID] = r.Data
		last = r.ID
	}
	if err = scan.Err(); err != nil {
		return nil, err
	}
	if len(result) != v.Sections[name] {
		return nil, fmt.Errorf("не совпало число записей в %s", path)
	}
	return result, nil
}

type Options struct {
	Section string `json:"section,omitempty" jsonschema:"Раздел из списка индексов"`
	Query   string `json:"query,omitempty" jsonschema:"Подстрока ID или значений до и после изменений"`
	Kind    string `json:"kind,omitempty" jsonschema:"Вид изменения added / removed / changed"`
	Details bool   `json:"details,omitempty" jsonschema:"Показать значения до и после"`
	Offset  int    `json:"offset,omitempty" jsonschema:"Пропустить столько совпадений"`
	Limit   int    `json:"limit,omitempty" jsonschema:"Число записей на странице от 1 до 100"`
}

func (opts Options) validate() error {
	switch opts.Kind {
	case "", "added", "removed", "changed":
	default:
		return fmt.Errorf("ожидался вид изменения added, removed или changed")
	}
	if !opts.Details && (opts.Offset != 0 || opts.Limit != 0) {
		return fmt.Errorf("для постраничного вывода укажите details")
	}
	return validatePage(opts.Offset, opts.Limit)
}

type counts struct {
	Added   int `json:"added"`
	Removed int `json:"removed"`
	Changed int `json:"changed"`
}

type change struct {
	Section string          `json:"section"`
	Kind    string          `json:"kind"`
	ID      string          `json:"id"`
	Before  json.RawMessage `json:"before,omitempty"`
	After   json.RawMessage `json:"after,omitempty"`
}

type Report struct {
	From       version           `json:"from"`
	To         version           `json:"to"`
	Skipped    []string          `json:"skipped,omitempty"`
	Sections   map[string]counts `json:"sections"`
	Total      int               `json:"total"`
	NextOffset int               `json:"nextOffset,omitempty"`
	Entries    []change          `json:"entries,omitempty"`
}

func changeKind(old, now json.RawMessage) string {
	switch {
	case bytes.Equal(old, now):
		return ""
	case old == nil:
		return "added"
	case now == nil:
		return "removed"
	default:
		return "changed"
	}
}

func (n *counts) add(kind string) {
	switch kind {
	case "added":
		n.Added++
	case "removed":
		n.Removed++
	case "changed":
		n.Changed++
	}
}

func (r *Report) compare(name string, a, b rows, opts Options) {
	ids := slices.Concat(slices.Collect(maps.Keys(a)), slices.Collect(maps.Keys(b)))
	slices.Sort(ids)
	filter := strings.ToLower(strings.TrimSpace(opts.Query))
	var n counts
	for _, id := range slices.Compact(ids) {
		old, now := a[id], b[id]
		kind := changeKind(old, now)
		if kind == "" || (opts.Kind != "" && opts.Kind != kind) || !matches(filter, id, old, now) {
			continue
		}
		n.add(kind)
		if opts.Details && inPage(r.Total, opts.Offset, opts.Limit) {
			r.Entries = append(r.Entries, change{name, kind, id, old, now})
		}
		r.Total++
	}
	r.Sections[name] = n
}

func Compare(from, to string, opts Options) (Report, error) {
	r := Report{Sections: map[string]counts{}}
	if err := opts.validate(); err != nil {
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
	names := slices.Clone(shared)
	if a.Version.Client == "" || b.Version.Client == "" {
		r.Skipped = extra
	} else {
		for _, name := range extra {
			_, left := a.Sections[name]
			_, right := b.Sections[name]
			if left && right {
				names = append(names, name)
			} else {
				r.Skipped = append(r.Skipped, name)
			}
		}
	}
	for _, name := range names {
		if opts.Section != "" && name != opts.Section {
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
		r.compare(name, before, after, opts)
	}
	if len(r.Sections) == 0 {
		return r, fmt.Errorf("нет общего раздела %q", opts.Section)
	}
	if opts.Details {
		r.NextOffset = nextPage(r.Total, opts.Offset, len(r.Entries))
	}
	return r, nil
}

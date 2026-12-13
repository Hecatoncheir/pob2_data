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
var extra = []string{"gems", "items", "rules", "texts"}

type rows map[string]json.RawMessage

func readIndex(dir string) (index, error) {
	var v index
	raw, err := os.ReadFile(filepath.Join(dir, "index.json"))
	if err != nil {
		return v, err
	}
	if err = json.Unmarshal(raw, &v); err != nil {
		return v, err
	}
	expected := shared
	if v.Version.Client != "" {
		expected = slices.Concat(shared, extra)
		slices.Sort(expected)
	}
	if v.Version.Tree == "" || !slices.Equal(slices.Sorted(maps.Keys(v.Sections)), expected) {
		return v, fmt.Errorf("неполный индекс %s", dir)
	}
	return v, nil
}

func (v index) read(dir, name string) (rows, error) {
	path := filepath.Join(dir, name+".jsonl")
	raw, err := os.ReadFile(path)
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
	Section, Query string
	Details        bool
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
	From     version           `json:"from"`
	To       version           `json:"to"`
	Skipped  []string          `json:"skipped,omitempty"`
	Sections map[string]counts `json:"sections"`
	Total    int               `json:"total"`
	Entries  []change          `json:"entries,omitempty"`
}

func (r *Report) compare(name string, a, b rows, opts Options) {
	ids := slices.Concat(slices.Collect(maps.Keys(a)), slices.Collect(maps.Keys(b)))
	slices.Sort(ids)
	filter := strings.ToLower(opts.Query)
	var n counts
	for _, id := range slices.Compact(ids) {
		old, now := a[id], b[id]
		if bytes.Equal(old, now) {
			continue
		}
		if filter != "" && !strings.Contains(strings.ToLower(id+" "+string(old)+" "+string(now)), filter) {
			continue
		}
		kind := "changed"
		switch {
		case old == nil:
			kind = "added"
			n.Added++
		case now == nil:
			kind = "removed"
			n.Removed++
		default:
			n.Changed++
		}
		r.Total++
		if opts.Details {
			r.Entries = append(r.Entries, change{name, kind, id, old, now})
		}
	}
	r.Sections[name] = n
}

func Compare(from, to string, opts Options) (Report, error) {
	r := Report{Sections: map[string]counts{}}
	a, err := readIndex(from)
	if err != nil {
		return r, err
	}
	b, err := readIndex(to)
	if err != nil {
		return r, err
	}
	r.From, r.To = a.Version, b.Version
	names := shared
	if a.Version.Client == "" || b.Version.Client == "" {
		r.Skipped = extra
	} else {
		names = slices.Concat(shared, extra)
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
	return r, nil
}

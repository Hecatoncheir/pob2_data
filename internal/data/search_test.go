package data

import (
	"os"
	"path/filepath"
	"testing"
)

func TestSearchPages(t *testing.T) {
	opts := SearchOptions{Section: "nodes", Limit: 7}
	a, err := Search("../../catalog", opts)
	if err != nil {
		t.Fatal(err)
	}
	if a.Total != 4788 || len(a.Entries) != 7 || a.NextOffset != 7 {
		t.Fatal(a.Total, a.NextOffset)
	}
	opts.Offset = a.NextOffset
	b, err := Search("../../catalog", opts)
	if err != nil || b.NextOffset != 14 || b.Entries[0].ID <= a.Entries[6].ID {
		t.Fatal(err)
	}
	opts.Offset = a.Total - 1
	last, err := Search("../../catalog", opts)
	if err != nil || len(last.Entries) != 1 || last.NextOffset != 0 {
		t.Fatal(err)
	}
	opts = SearchOptions{Section: "gems", Query: "МОРОЗНЫЙ ШАР", ID: "Metadata/Items/Gems/SkillGemFrostbolt"}
	gem, err := Search("../../catalog", opts)
	if err != nil || gem.Total != 1 || gem.Entries[0].ID != opts.ID {
		t.Fatal(err, gem.Total)
	}
}

func TestPageLimits(t *testing.T) {
	for _, opts := range []SearchOptions{{Section: "bad"}, {Offset: -1}, {Limit: 101}} {
		if _, err := Search("../../catalog", opts); err == nil {
			t.Fatal(opts)
		}
	}
	for _, opts := range []Options{{Kind: "bad"}, {Limit: 1}, {Details: true, Limit: 101}, {Details: true, Offset: -1}} {
		if _, err := Compare("../../catalog", "../../catalog", opts); err == nil {
			t.Fatal(opts)
		}
	}
	r, err := Compare("../../history/0.5.5", "../../catalog", Options{Kind: "removed", Details: true, Limit: 5, Offset: 110})
	if err != nil || r.Total != 111 || len(r.Entries) != 1 || r.NextOffset != 0 {
		t.Fatal(r.Total, err)
	}
}

func TestIndexLinks(t *testing.T) {
	out := t.TempDir()
	other := t.TempDir()
	if err := os.WriteFile(filepath.Join(other, "index.json"), []byte("{}"), 0600); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(other, filepath.Join(out, "link")); err != nil {
		t.Skip(err)
	}
	l := Library{Root: "../..", Output: out}
	if _, err := l.IndexPath("out/link"); err == nil {
		t.Fatal("переход к внешней папке")
	}
	if _, err := readInside(out, "link/index.json"); err == nil {
		t.Fatal("переход через внешнюю ссылку")
	}
}

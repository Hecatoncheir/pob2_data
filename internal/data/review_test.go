package data

import (
	"path/filepath"
	"testing"
)

func TestReview(t *testing.T) {
	v := vocabulary{}
	if err := v.passive("nodes", "abc", []byte(`{"passive":{"lines":["+10 life"]}}`)); err != nil {
		t.Fatal(err)
	}
	w := vocabulary{}
	if err := w.passive("overrides", "other", []byte(`{"lines":["+15 life","-1 life"]}`)); err != nil {
		t.Fatal(err)
	}
	if err := w.gem("gem", []byte(`{"actions":[{"trigger":{"parts":[{"flags":["is_aoe"],"stats":{"damage":2}}],"quality":{"area":1}}}]}`)); err != nil {
		t.Fatal(err)
	}
	r := ReviewPage{Counts: map[string]int{}}
	r.compare(v, w)
	r.rules(rows{"a": []byte("1"), "b": []byte("1")}, rows{"b": []byte("2")})
	r.page(1, 2)
	if r.Total != 6 || r.NextOffset != 3 || r.Entries[0].Key != "-# life" || r.Counts["stats"] != 1 {
		t.Fatal(r)
	}
}
func TestReviewCatalog(t *testing.T) {
	p := filepath.Join("..", "..", "catalog")
	r, err := Review(p, p, 0, 10)
	if err != nil || r.Total != 0 || len(r.Skipped) != 0 {
		t.Fatal(r, err)
	}
	r, err = Review(filepath.Join("..", "..", "history", "0.5.5"), p, 0, 3)
	if err != nil || r.Total < 4 || r.NextOffset != 3 || len(r.Skipped) != 2 {
		t.Fatal(r, err)
	}
}

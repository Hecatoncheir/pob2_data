package data

import (
	"math"
	"testing"
)

func TestEffects(t *testing.T) {
	index := effectIndex{}
	index.add(Passive{ID: "B", Lines: []string{"-7% more", "-1.5% more", "+15% more"}})
	index.add(Passive{ID: "A", Lines: []string{"-8% more"}})
	rows := index.matches("MORE")
	if len(rows) != 2 || rows[0].Pattern != "-#% more" || rows[0].Count != 3 || rows[0].ID != "A" || rows[0].Example != "-8% more" {
		t.Fatal(rows)
	}
	p, err := Effects("../../data", EffectOptions{Query: "freeze buildup", Limit: 1})
	if err != nil || len(p.Rows) != 1 || p.Rows[0].Count < 44 || p.NextOffset != 1 {
		t.Fatal(p, err)
	}
	p, err = Effects("../../data", EffectOptions{Offset: math.MaxInt})
	if err != nil || p.NextOffset != 0 || len(p.Rows) != 0 {
		t.Fatal(p, err)
	}
}

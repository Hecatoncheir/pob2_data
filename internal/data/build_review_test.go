package data

import (
	"strings"
	"testing"
)

func TestCompareBuildReports(t *testing.T) {
	a := `{"to":{"tree":"1"},"status":"partial","after":{"Life":1,"FullDPS":0},"warnings":["a"],"stages":[{"after":{"level":2,"stats":{"Life":2},"issues":{"pending":[{"path":"item","code":"invalid","message":"old"}]}}}]}`
	b := `{"to":{"tree":"2"},"status":"partial","after":{"Life":1},"warnings":["b"],"stages":[{"after":{"level":2,"stats":{"Life":3},"issues":{"pending":[]}}}]}`
	r, err := CompareBuild([]byte(a), []byte(b))
	if err != nil || len(r.Steps) != 2 {
		t.Fatal(r, err)
	}
	first, next := r.Steps[0], r.Steps[1]
	if first.Compared != 2 || len(first.Changes) != 1 || first.Changes[0].After != nil || *first.Changes[0].Before != 0 || first.Added[0] != "b" || first.Removed[0] != "a" {
		t.Fatal(first)
	}
	if next.Level != 2 || len(next.Removed) != 1 || len(next.Changes) != 1 || *next.Changes[0].After != 3 {
		t.Fatal(next)
	}
	for _, bad := range []string{"{}", strings.Replace(b, "level\":2", "level\":3", 1), strings.Replace(b, "stages", "old", 1), strings.Replace(b, "warnings", "conflicts", 1)} {
		if _, err := CompareBuild([]byte(a), []byte(bad)); err == nil {
			t.Fatal(bad)
		}
	}
	legacy := strings.Replace(b, "issues", "legacy", 1)
	r, err = CompareBuild([]byte(a), []byte(legacy))
	if err != nil || r.Steps[1].MessagesCompared || len(r.Steps[1].Removed) != 0 {
		t.Fatal(r, err)
	}
}

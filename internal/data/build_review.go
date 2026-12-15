package data

import (
	"encoding/json"
	"fmt"
	"maps"
	"slices"
)

// Проекция результата pob_league_review. Для сравнения достаточно чисел
// и диагностики, содержимое XML и заметки не требуются.
type BuildVersion struct {
	League   string `json:"league"`
	Tree     string `json:"tree"`
	Client   string `json:"client"`
	Revision string `json:"revision"`
	Rules    string `json:"rules"`
}

type stageIssue struct {
	Code    string `json:"code"`
	Path    string `json:"path"`
	Message string `json:"message"`
}

type stageResult struct {
	Level  int                `json:"level"`
	Status string             `json:"status"`
	Stats  map[string]float64 `json:"stats"`
	Issues *struct {
		Pending []stageIssue `json:"pending"`
	} `json:"issues"`
}

type buildReview struct {
	To        BuildVersion       `json:"to"`
	Status    string             `json:"status"`
	After     map[string]float64 `json:"after"`
	Conflicts []string           `json:"conflicts"`
	Warnings  []string           `json:"warnings"`
	Stages    []struct {
		After stageResult `json:"after"`
	} `json:"stages"`
}

type ValueChange struct {
	Stat   string   `json:"stat"`
	Before *float64 `json:"before"`
	After  *float64 `json:"after"`
}

type StepDelta struct {
	Step             int           `json:"step"`
	Level            int           `json:"level,omitempty"`
	Before           string        `json:"before"`
	After            string        `json:"after"`
	Compared         int           `json:"compared"`
	Changes          []ValueChange `json:"changes,omitempty"`
	MessagesCompared bool          `json:"messagesCompared"`
	Added            []string      `json:"added,omitempty"`
	Removed          []string      `json:"removed,omitempty"`
}

type BuildDelta struct {
	From  BuildVersion `json:"from"`
	To    BuildVersion `json:"to"`
	Steps []StepDelta  `json:"steps"`
}

type point struct {
	level    int
	status   string
	values   map[string]float64
	messages []string
}

func (r buildReview) point(i int) point {
	if i == 0 {
		return point{0, r.Status, r.After, append([]string{}, r.Warnings...)}
	}
	p := r.Stages[i-1].After
	result := point{level: p.Level, status: p.Status, values: p.Stats}
	if p.Issues != nil {
		result.messages = []string{}
		for _, x := range p.Issues.Pending {
			result.messages = append(result.messages, fmt.Sprintf("%s · %s · %s", x.Code, x.Path, x.Message))
		}
	}
	return result
}

func value(m map[string]float64, key string) *float64 {
	v, ok := m[key]
	if !ok {
		return nil
	}
	return &v
}

func subtractMessages(a, b []string) []string {
	seen := map[string]bool{}
	for _, msg := range b {
		seen[msg] = true
	}
	var result []string
	for _, msg := range a {
		if !seen[msg] {
			result = append(result, msg)
			seen[msg] = true
		}
	}
	slices.Sort(result)
	return result
}

func diffPoints(i int, a, b point) (StepDelta, error) {
	d := StepDelta{Step: i, Level: a.level, Before: a.status, After: b.status}
	if a.level != b.level || i != 0 && a.level < 1 {
		return d, fmt.Errorf("уровни на этапе %d не совпадают или не указаны", i)
	}
	if len(a.values) == 0 || len(b.values) == 0 {
		return d, fmt.Errorf("нет расчёта на этапе %d", i)
	}
	all := maps.Clone(a.values)
	maps.Copy(all, b.values)
	d.Compared = len(all)
	for _, key := range slices.Sorted(maps.Keys(all)) {
		x, y := value(a.values, key), value(b.values, key)
		if x == nil || y == nil || *x != *y {
			d.Changes = append(d.Changes, ValueChange{key, x, y})
		}
	}
	d.MessagesCompared = a.messages != nil && b.messages != nil
	if d.MessagesCompared {
		d.Added = subtractMessages(b.messages, a.messages)
		d.Removed = subtractMessages(a.messages, b.messages)
	}
	return d, nil
}

func parseReview(raw json.RawMessage) (buildReview, error) {
	var r buildReview
	if err := json.Unmarshal(raw, &r); err != nil {
		return r, err
	}
	if len(r.Conflicts) > 0 {
		return r, fmt.Errorf("есть конфликты переноса, сначала исправьте их в копии сборки")
	}
	if r.To.Tree == "" || r.Status == "" || r.After == nil {
		return r, fmt.Errorf("нужен результат проверки сборки через pob_league_review")
	}
	return r, nil
}

func CompareBuild(before, after json.RawMessage) (BuildDelta, error) {
	var d BuildDelta
	a, err := parseReview(before)
	if err != nil {
		return d, err
	}
	b, err := parseReview(after)
	if err != nil {
		return d, err
	}
	if len(a.Stages) != len(b.Stages) {
		return d, fmt.Errorf("в планах разное число этапов")
	}
	d.From, d.To = a.To, b.To
	for i := 0; i <= len(a.Stages); i++ {
		entry, err := diffPoints(i, a.point(i), b.point(i))
		if err != nil {
			return BuildDelta{}, err
		}
		d.Steps = append(d.Steps, entry)
	}
	return d, nil
}

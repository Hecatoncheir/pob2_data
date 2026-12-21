// Package data готовит сопоставимые по ID срезы официальных данных.
package data

import (
	"compress/gzip"
	"encoding/json"
	"fmt"
	"os"
	"slices"
)

type Graph struct {
	Version string
	Nodes   map[int]node
	Classes map[string]character
}

type Passive struct {
	ID      string             `json:"id"`
	Name    string             `json:"name"`
	Lines   []string           `json:"lines,omitempty"`
	Stats   map[string]float64 `json:"stats,omitempty"`
	Unknown int                `json:"unknown,omitempty"`
}

type node struct {
	Passive
	Kind, Branch, QuestFlag string
	Edges, Requires         []int
	Free, Locked            bool
	Parent                  int
}

type character struct {
	ID, Start, Strength, Dexterity, Intelligence int
	Branches                                     []struct {
		Name, ID  string
		Start     int
		Overrides map[int]Passive
	}
	Overrides map[int]Passive
}

func readTree(dir, path string) (*Graph, error) {
	root, err := os.OpenRoot(dir)
	if err != nil {
		return nil, err
	}
	defer root.Close()
	f, err := root.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	r, err := gzip.NewReader(f)
	if err != nil {
		return nil, err
	}
	defer r.Close()
	var graph Graph
	if err = json.NewDecoder(r).Decode(&graph); err != nil {
		return nil, err
	}
	if graph.Version == "" || len(graph.Classes) == 0 || len(graph.Nodes) == 0 {
		return nil, fmt.Errorf("неполное дерево %s", path)
	}
	return &graph, nil
}

func (g *Graph) positions(c Catalog) error {
	for index, v := range g.Nodes {
		links := make([]string, 0, len(v.Edges))
		for _, n := range v.Edges {
			id := g.Nodes[n].ID
			if id == "" {
				return fmt.Errorf("узел %s ссылается на отсутствующую позицию %d", v.ID, n)
			}
			links = append(links, id)
		}
		slices.Sort(links)
		parent := g.Nodes[v.Parent].ID
		if index <= 0 || v.Parent != 0 && parent == "" {
			return fmt.Errorf("неверная позиция или родитель %s", v.ID)
		}
		entry := record{"passive": v.Passive, "index": index, "kind": v.Kind, "branch": v.Branch, "free": v.Free, "locked": v.Locked, "links": links, "parent": parent}
		if len(v.Requires) > 0 {
			entry["requires"] = v.Requires
		}
		if v.QuestFlag != "" {
			entry["questFlag"] = v.QuestFlag
		}
		if err := c["nodes"].put(v.ID, entry); err != nil {
			return err
		}
	}
	return nil
}

func (g *Graph) overrides(c Catalog, scope string, changes map[int]Passive) error {
	for index, v := range changes {
		id := g.Nodes[index].ID
		if id == "" {
			return fmt.Errorf("нет позиции %d для замены %s", index, scope)
		}
		if err := c["overrides"].put(scope+"/"+id, v); err != nil {
			return err
		}
	}
	return nil
}

func (g *Graph) class(c Catalog, name string, ch character) error {
	start := g.Nodes[ch.Start].ID
	if start == "" {
		return fmt.Errorf("нет старта для %s", name)
	}
	c["classes"][name] = record{"index": ch.ID, "start": start, "str": ch.Strength, "int": ch.Intelligence, "dex": ch.Dexterity}
	if err := g.overrides(c, name, ch.Overrides); err != nil {
		return err
	}
	for i, b := range ch.Branches {
		if b.Start == 0 {
			continue
		}
		key := name + "/" + b.Name
		start := g.Nodes[b.Start].ID
		if start == "" {
			return fmt.Errorf("нет старта восхождения %s", key)
		}
		if err := c["ascendancies"].put(key, record{"index": i + 1, "start": start, "id": b.ID}); err != nil {
			return err
		}
		if err := g.overrides(c, key, b.Overrides); err != nil {
			return err
		}
	}
	return nil
}

func (g *Graph) catalog() (Catalog, error) {
	c := Catalog{"nodes": {}, "classes": {}, "ascendancies": {}, "overrides": {}}
	if err := g.positions(c); err != nil {
		return nil, err
	}
	for name, ch := range g.Classes {
		if err := g.class(c, name, ch); err != nil {
			return nil, err
		}
	}
	return c, nil
}

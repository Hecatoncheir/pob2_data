package data

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"path/filepath"
	"slices"
	"strconv"
)

type record map[string]any
type section map[string]any
type Catalog map[string]section

func (s section) put(id string, entry any) error {
	if _, ok := s[id]; ok || id == "" {
		return fmt.Errorf("пустой или повторный ID %q", id)
	}
	s[id] = entry
	return nil
}

type version struct {
	League string `json:"league,omitempty"`
	Tree   string `json:"tree"`
	Client string `json:"client,omitempty"`
}

type client struct {
	Build       int
	Gems, Items []record
	Texts       map[string]string
}

type parameters struct {
	Build, League, Catalog string
	Items                  []record
}

func object(dir, path string) (record, error) {
	raw, err := readInside(dir, path)
	if err != nil {
		return nil, err
	}
	var obj record
	err = json.Unmarshal(raw, &obj)
	return obj, err
}

func (c Catalog) clientTables(dir string) (version, error) {
	var v version
	raw, err := readInside(dir, "ui/client-data.json")
	if err != nil {
		return v, err
	}
	var db client
	if err = json.Unmarshal(raw, &db); err != nil {
		return v, err
	}
	v.Client = strconv.Itoa(db.Build)
	meta, err := readInside(dir, "engine/clientmeta/client.json")
	if err != nil {
		return v, err
	}
	var p parameters
	if err = json.Unmarshal(meta, &p); err != nil {
		return v, err
	}
	if p.Build != v.Client || p.League == "" || p.Catalog != fmt.Sprintf("%x", sha256.Sum256(raw)) {
		return v, fmt.Errorf("каталог не соответствует версии или SHA-256 метаданных клиента")
	}
	v.League = p.League
	if err = c.addBase(db, p); err != nil {
		return v, err
	}
	if err = c.addParameters(dir, v.Client); err != nil {
		return v, err
	}
	if err = c.actions(dir, v.Client); err != nil {
		return v, err
	}
	if err = c.affinities(dir, v.Client); err != nil {
		return v, err
	}
	return v, c.encounters(dir, v.Client)
}

func (c Catalog) addBase(db client, p parameters) error {
	if db.Build <= 0 || len(db.Items) == 0 || len(db.Gems) == 0 || len(db.Items) != len(p.Items) {
		return fmt.Errorf("неполный каталог клиента")
	}
	c["items"] = section{}
	c["gems"] = section{}
	c["texts"] = section{}
	c["rules"] = section{}
	for i, item := range db.Items {
		base := p.Items[i]
		id, _ := base["id"].(string)
		if err := c["items"].put(id, record{"base": item, "parameters": base}); err != nil {
			return err
		}
	}
	for _, gem := range db.Gems {
		id, _ := gem["id"].(string)
		if err := c["gems"].put(id, record{"gem": gem}); err != nil {
			return err
		}
	}
	for key, text := range db.Texts {
		c["texts"][key] = text
	}
	return nil
}

// Техническая смена сборки не должна создавать ложные изменения всех правил.
func (c Catalog) addParameters(dir, build string) error {
	for _, part := range []string{"clientmeta", "resource", "resistance"} {
		data, err := object(dir, filepath.Join("engine", part, "client.json"))
		if err != nil {
			return err
		}
		if data["build"] != build {
			return fmt.Errorf("%s относится к другому клиенту", part)
		}
		if err := c.addPart(part, data); err != nil {
			return err
		}
	}
	return nil
}

func (c Catalog) linkGems(key string, m map[string]any) {
	for id, val := range m {
		if gem, ok := c["gems"][id].(record); ok {
			gem[key] = val
		} else {
			c["rules"][key+"/"+id] = val
		}
	}
}

func Load(dir string, previous bool) (Catalog, version, error) {
	filename := "tree.json.gz"
	if previous {
		filename = "previous.json.gz"
	}
	g, err := readTree(dir, filepath.Join("engine/native", filename))
	if err != nil {
		return nil, version{}, err
	}
	c, err := g.catalog()
	if err != nil || previous {
		return c, version{Tree: g.Version}, err
	}
	v, err := c.clientTables(dir)
	v.Tree = g.Version
	return c, v, err
}

type row struct {
	ID   string          `json:"id"`
	Data json.RawMessage `json:"data"`
}

type index struct {
	Version  version           `json:"version"`
	Sections map[string]int    `json:"sections"`
	SHA256   map[string]string `json:"sha256"`
}

func serialize(s section) ([]byte, error) {
	var out bytes.Buffer
	enc := json.NewEncoder(&out)
	enc.SetEscapeHTML(false)
	for _, key := range slices.Sorted(maps.Keys(s)) {
		if err := enc.Encode(struct {
			ID   string `json:"id"`
			Data any    `json:"data"`
		}{key, s[key]}); err != nil {
			return nil, err
		}
	}
	return out.Bytes(), nil
}

func Index(dir, out string, previous bool) error {
	c, v, err := Load(dir, previous)
	if err != nil {
		return err
	}
	meta := index{v, map[string]int{}, map[string]string{}}
	if err = os.Mkdir(out, 0755); err != nil {
		return err
	}
	for name, s := range c {
		data, err := serialize(s)
		if err != nil {
			return err
		}
		meta.Sections[name] = len(s)
		meta.SHA256[name] = fmt.Sprintf("%x", sha256.Sum256(data))
		if err = os.WriteFile(filepath.Join(out, name+".jsonl"), data, 0644); err != nil {
			return err
		}
	}
	body, err := json.MarshalIndent(meta, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(out, "index.json"), append(body, '\n'), 0644)
}

func (c Catalog) addPart(part string, data record) error {
	for key, val := range data {
		switch key {
		case "build", "league", "catalog", "items":
		case "chargeSkills", "triggers", "minions", "offence", "attacks", "casts", "crit", "levels", "ongoing", "supports", "tags", "variants", "reservation", "rules":
			m, ok := val.(map[string]any)
			if !ok {
				return fmt.Errorf("ожидались параметры камней %s", key)
			}
			c.linkGems(part+"/"+key, m)
		default:
			c["rules"][part+"/"+key] = val
		}
	}
	return nil
}

func (c Catalog) encounters(dir, build string) error {
	data, err := object(dir, "engine/clientmeta/encounters.json")
	if err != nil {
		return err
	}
	monsters, ok := data["monsters"].(map[string]any)
	if !ok || len(monsters) == 0 || data["build"] != build {
		return fmt.Errorf("неверная версия или пустая таблица противников")
	}
	c["monsters"] = section(monsters)
	for k, v := range data {
		if k != "build" && k != "monsters" {
			c["rules"]["encounters/"+k] = v
		}
	}
	return nil
}

func (c Catalog) actions(dir, build string) error {
	data, err := object(dir, "engine/clientmeta/actions.json")
	if err != nil {
		return err
	}
	m, ok := data["actions"].(map[string]any)
	if !ok || data["build"] != build || len(m) != len(c["gems"]) {
		return fmt.Errorf("неполная таблица действий или другая версия клиента")
	}
	for id := range c["gems"] {
		chains, ok := m[id].([]any)
		if !ok || len(chains) == 0 {
			return fmt.Errorf("для %s нет действий", id)
		}
	}
	rules, ok := data["hazards"].(map[string]any)
	if !ok || len(rules) == 0 {
		return fmt.Errorf("нет правил срабатывания ловушек")
	}
	c["rules"]["actions/hazards"] = rules
	c.linkGems("actions", m)
	return nil
}

// Каждая строка имеет стабильный ключ даже при переводе названия самоцвета.
func (c Catalog) affinities(dir, build string) error {
	data, err := object(dir, "engine/clientmeta/affinities.json")
	if err != nil {
		return err
	}
	rows, _ := data["variants"].([]any)
	lines, _ := data["properties"].(map[string]any)
	if data["build"] != build || len(rows) == 0 || len(lines) == 0 {
		return fmt.Errorf("неверная версия или пустая таблица родственных свойств")
	}
	for _, value := range rows {
		row, _ := value.(map[string]any)
		selector, _ := row["selector"].(string)
		name, _ := row["name"].(string)
		effects, _ := row["bonuses"].([]any)
		if selector == "" || name == "" || len(effects) == 0 {
			return fmt.Errorf("нет ключа, названия или прибавок родственного свойства")
		}
		if err := c["rules"].put(fmt.Sprintf("affinities/%s/%v", selector, row["index"]), row); err != nil {
			return err
		}
	}
	raw, err := json.Marshal(lines)
	if err != nil {
		return err
	}
	return c["rules"].put("affinities/properties", record{"count": len(lines), "sha256": fmt.Sprintf("%x", sha256.Sum256(raw))})
}

// Package mcpserver предоставляет доступ к локальным данным через MCP по stdio.
package mcpserver

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/Hecatoncheir/pob2_data/internal/data"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type workspace struct {
	data.Library
	bundles string
}

func Run(ctx context.Context, flags *flag.FlagSet, args []string) error {
	var w workspace
	flags.StringVar(&w.Root, "root", ".", "Корень доверенной копии pob2_data")
	flags.StringVar(&w.Output, "out-dir", "", "Существующая папка для новых результатов")
	flags.StringVar(&w.bundles, "bundles", "", "Копия папки Bundles2")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 {
		return fmt.Errorf("ожидались только флаги сервера")
	}
	if err := w.resolve(); err != nil {
		return err
	}
	return w.server().Run(ctx, &mcp.StdioTransport{})
}

func absoluteDir(path string) (string, error) {
	abs, err := filepath.Abs(path)
	if err != nil {
		return "", err
	}
	dir, err := filepath.EvalSymlinks(abs)
	if err != nil {
		return "", err
	}
	st, err := os.Stat(dir)
	if err != nil {
		return "", err
	}
	if !st.IsDir() {
		return "", fmt.Errorf("требуется папка %s", dir)
	}
	return dir, nil
}

// Папку записи нельзя размещать в клиенте или его копии Bundles2.
func (w workspace) insideClient() bool {
	for dir := w.Output; dir != ""; dir = filepath.Dir(dir) {
		if dir == w.bundles || strings.EqualFold(filepath.Base(dir), "Bundles2") {
			return true
		}
		if _, err := os.Stat(filepath.Join(dir, "Bundles2", "_.index.bin")); err == nil {
			return true
		}
		if filepath.Dir(dir) == dir {
			break
		}
	}
	return false
}

func (w *workspace) resolve() error {
	if w.Root == "" {
		return fmt.Errorf("задайте --root")
	}
	for _, path := range []*string{&w.Root, &w.Output, &w.bundles} {
		if *path == "" {
			continue
		}
		dir, err := absoluteDir(*path)
		if err != nil {
			return err
		}
		*path = dir
	}
	if w.insideClient() {
		return fmt.Errorf("выберите папку результатов вне клиента и Bundles2")
	}
	_, err := w.List()
	return err
}

func (w workspace) server() *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: "pob2_data", Version: "0.1.0"}, nil)
	add(s, "list", "Список доступных индексов, версий и разделов. Для поиска и сравнения используйте их имена.", true, w.list)
	add(s, "effects", "Сгруппировать свойства пассивов GGG по шаблону и частоте. Включает восхождения и замены.", true, w.effects)
	add(s, "search", "Поиск по данным GGG, включая неизменённые записи. По умолчанию индекс catalog и 10 результатов. Для продолжения передайте nextOffset как offset.", true, w.search)
	add(s, "compare_build", "Сравнить два результата pob_league_review для одной сборки, включая список ограничений по этапам. Передавайте содержимое отчётов без XML.", true, compareBuild)
	add(s, "review", "Новые шаблоны пассивных свойств, ключи действий и изменения таблиц для проверки формул. Это кандидаты на проверку, поддержка в движке не определена.", true, w.review)
	add(s, "compare", "Сравнить индексы по ID. По умолчанию сводка. При details=true до 10 строк на странице. Следующая страница через nextOffset и offset.", true, w.compare)
	add(s, "manifest", "Получить версию, размеры разделов и фактические SHA-256 комплекта.", true, w.manifest)
	add(s, "verify", "Сверить полный комплект с release.json. При успехе вернуть проверенный манифест.", true, w.verify)
	if w.Output != "" {
		add(s, "index", "Создать новый индекс для сравнения в папке результатов. Вернуть имя для поиска и сравнения.", false, w.index)
		add(s, "pack", "Собрать проверенный ZIP для мастерской в папке результатов. Существующий файл не заменяется.", false, w.pack)
	}
	if w.bundles != "" {
		add(s, "scan", "Проверить копию архивов клиента по sources.json. Поле changed показывает несовпадения.", true, w.scan)
		if w.Output != "" {
			add(s, "prepare", "Подготовить комплект из указанной при запуске копии клиента. Требует локальных зависимостей. Не заменяет файлы.", false, w.prepare)
		}
	}
	return s
}

// Записи разных разделов GGG имеют разную форму. SDK сериализует результат
// как structuredContent и дублирует его в текстовом блоке для простых клиентов.
func add[In any](s *mcp.Server, name, description string, read bool, fn func(context.Context, In) (any, error)) {
	no := false
	tool := &mcp.Tool{Name: "pob2_data_" + name, Description: description, Annotations: &mcp.ToolAnnotations{
		ReadOnlyHint: read, DestructiveHint: &no, OpenWorldHint: &no,
	}}
	mcp.AddTool(s, tool, func(ctx context.Context, _ *mcp.CallToolRequest, in In) (*mcp.CallToolResult, any, error) {
		result, err := fn(ctx, in)
		return nil, result, err
	})
}

type effectInput struct {
	sourceInput
	data.EffectOptions
}

func (w workspace) effects(_ context.Context, in effectInput) (any, error) {
	dir, err := w.source(in.Source)
	if err != nil {
		return nil, err
	}
	return data.Effects(dir, in.EffectOptions)
}

type searchInput struct {
	Index string `json:"index,omitempty" jsonschema:"Имя индекса из pob2_data_list. По умолчанию catalog"`
	data.SearchOptions
}

type compareInput struct {
	From string `json:"from" jsonschema:"Исходный индекс из pob2_data_list"`
	To   string `json:"to" jsonschema:"Новый индекс из pob2_data_list"`
	data.Options
}

type sourceInput struct {
	Source string `json:"source,omitempty" jsonschema:"Комплект data или результат out/имя от pob2_data_prepare"`
}

func (w workspace) list(context.Context, struct{}) (any, error) {
	return w.List()
}

func (w workspace) search(_ context.Context, in searchInput) (any, error) {
	if in.Index == "" {
		in.Index = "catalog"
	}
	path, err := w.IndexPath(in.Index)
	if err != nil {
		return nil, err
	}
	return data.Search(path, in.SearchOptions)
}

func (w workspace) compare(_ context.Context, in compareInput) (any, error) {
	from, err := w.IndexPath(in.From)
	if err != nil {
		return nil, err
	}
	to, err := w.IndexPath(in.To)
	if err != nil {
		return nil, err
	}
	if in.Details && in.Limit == 0 {
		in.Limit = data.DefaultLimit
	}
	return data.Compare(from, to, in.Options)
}

func (w workspace) source(name string) (string, error) {
	if name == "" || name == "data" {
		return filepath.Join(w.Root, "data"), nil
	}
	if strings.HasPrefix(name, "out/") {
		return w.IndexPath(name)
	}
	return "", fmt.Errorf("укажите data или комплект из папки результатов")
}

func (w workspace) manifest(_ context.Context, in sourceInput) (any, error) {
	dir, err := w.source(in.Source)
	if err != nil {
		return nil, err
	}
	return data.Describe(dir)
}

func (w workspace) verify(_ context.Context, in sourceInput) (any, error) {
	dir, err := w.source(in.Source)
	if err != nil {
		return nil, err
	}
	return data.Verify(dir, filepath.Join(w.Root, "release.json"))
}

type reviewInput struct {
	From   string `json:"from"`
	To     string `json:"to"`
	Offset int    `json:"offset,omitempty"`
	Limit  int    `json:"limit,omitempty"`
}

func (w workspace) review(_ context.Context, in reviewInput) (any, error) {
	from, err := w.IndexPath(in.From)
	if err != nil {
		return nil, err
	}
	to, err := w.IndexPath(in.To)
	if err != nil {
		return nil, err
	}
	return data.Review(from, to, in.Offset, in.Limit)
}

type buildInput struct {
	Before map[string]any `json:"before"`
	After  map[string]any `json:"after"`
}

func compareBuild(_ context.Context, in buildInput) (any, error) {
	before, err := json.Marshal(in.Before)
	if err != nil {
		return nil, err
	}
	after, err := json.Marshal(in.After)
	if err != nil {
		return nil, err
	}
	return data.CompareBuild(before, after)
}

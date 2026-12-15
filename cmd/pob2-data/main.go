// Команда pob2-data подготавливает и проверяет отдельный выпуск данных мастерской.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"

	"github.com/Hecatoncheir/pob2_data/internal/data"
	"github.com/Hecatoncheir/pob2_data/internal/mcpserver"
	"github.com/Hecatoncheir/pob2_data/internal/pipeline"
)

const help = `pob2-data — данные Path of Exile 2. Запуск из корня проекта.
  list      [--root .] [--out-dir ПАПКА]
  effects   [--data data] [--query ТЕКСТ] [--offset N --limit N]
  search    [--index catalog] [--section РАЗДЕЛ] [--query ТЕКСТ] [--id ID] [--offset N --limit N]
  mcp       [--root .] [--out-dir ПАПКА] [--bundles КОПИЯ/Bundles2]
  verify    [--data data] [--lock release.json]
  manifest  [--data data]                        вывести версии, размеры каталогов и SHA-256
  index     [--data data] --out ПАПКА [--previous]
  compare-build --from ДО.json --to ПОСЛЕ.json
  review    --from ПАПКА --to ПАПКА [--offset N --limit N]
  compare   --from ПАПКА --to ПАПКА [--section nodes] [--query ТЕКСТ] [--kind ВИД] [--details [--offset N --limit N]]
  pack      [--data data] [--lock release.json] --out ФАЙЛ.zip
  scan      --bundles КОПИЯ/Bundles2
  prepare   --bundles КОПИЯ/Bundles2 --out ПАПКА [--tree ggg-tree.zip] [--previous data.json]
Существующие пакеты и папки вывода не заменяются.`

func main() {
	if err := run(os.Args[1:]); err != nil {
		var exit *exec.ExitError
		if errors.As(err, &exit) {
			os.Exit(exit.ExitCode())
		}
		if errors.Is(err, flag.ErrHelp) {
			return
		}
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(args []string) error {
	if len(args) == 0 || args[0] == "--help" || args[0] == "help" {
		fmt.Println(help)
		return nil
	}
	action := args[0]
	if action == "prepare" || action == "scan" {
		cmd := pipeline.Command(context.Background(), ".", args...)
		cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
		return cmd.Run()
	}
	return local(action, args[1:])
}

func local(action string, args []string) error {
	flags := flag.NewFlagSet(action, flag.ContinueOnError)
	switch action {
	case "mcp":
		return mcpserver.Run(context.Background(), flags, args)
	case "list":
		return list(flags, args)
	case "effects":
		return effects(flags, args)
	case "search":
		return search(flags, args)
	case "compare-build":
		return compareBuild(flags, args)
	case "review":
		return review(flags, args)
	case "compare":
		return compare(flags, args)
	default:
		return packages(action, flags, args)
	}
}

func packages(action string, flags *flag.FlagSet, args []string) error {
	dir := flags.String("data", "data", "Папка исходных пакетов")
	var lock, out string
	var previous bool
	if action == "pack" || action == "verify" {
		flags.StringVar(&lock, "lock", "release.json", "Проверенный манифест")
	}
	if action == "index" {
		flags.BoolVar(&previous, "previous", false, "Только архивное дерево")
	}
	if action == "pack" || action == "index" {
		flags.StringVar(&out, "out", "", "Новый путь для вывода")
	}
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 {
		return errors.New(help)
	}
	if (action == "pack" || action == "index") && out == "" {
		return errors.New("укажите новый путь --out")
	}
	switch action {
	case "verify":
		_, err := data.Verify(*dir, lock)
		if err == nil {
			fmt.Println("Версии, каталоги и контрольные суммы совпадают.")
		}
		return err
	case "manifest":
		v, err := data.Describe(*dir)
		if err != nil {
			return err
		}
		_, err = os.Stdout.Write(v.JSON())
		return err
	case "pack":
		return data.Pack(*dir, lock, out)
	case "index":
		return data.Index(*dir, out, previous)
	default:
		return errors.New(help)
	}
}

func compare(flags *flag.FlagSet, args []string) error {
	var opts data.Options
	from := flags.String("from", "", "Исходный индекс")
	to := flags.String("to", "", "Целевой индекс")
	flags.StringVar(&opts.Section, "section", "", "Раздел")
	flags.StringVar(&opts.Query, "query", "", "Поиск по ID и содержимому")
	flags.StringVar(&opts.Kind, "kind", "", "added / removed / changed")
	page(flags, &opts.Offset, &opts.Limit)
	flags.BoolVar(&opts.Details, "details", false, "Строки до и после")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *from == "" || *to == "" || flags.NArg() != 0 {
		return errors.New(help)
	}
	result, err := data.Compare(*from, *to, opts)
	if err != nil {
		return err
	}
	return output(result)
}

func output(result any) error {
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	return enc.Encode(result)
}

func page(flags *flag.FlagSet, offset, limit *int) {
	flags.IntVar(offset, "offset", 0, "Сколько совпадений пропустить")
	flags.IntVar(limit, "limit", 0, "Число записей на странице от 1 до 100")
}

func list(flags *flag.FlagSet, args []string) error {
	var library data.Library
	flags.StringVar(&library.Root, "root", ".", "Папка проекта")
	flags.StringVar(&library.Output, "out-dir", "", "Дополнительная папка индексов")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 {
		return errors.New(help)
	}
	result, err := library.List()
	if err != nil {
		return err
	}
	return output(result)
}

func effects(flags *flag.FlagSet, args []string) error {
	var opts data.EffectOptions
	dir := flags.String("data", "data", "Папка исходных пакетов")
	flags.StringVar(&opts.Query, "query", "", "Часть шаблона")
	flags.IntVar(&opts.Offset, "offset", 0, "Смещение")
	flags.IntVar(&opts.Limit, "limit", data.DefaultLimit, "Число записей")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 {
		return errors.New(help)
	}
	result, err := data.Effects(*dir, opts)
	if err != nil {
		return err
	}
	return output(result)
}

func search(flags *flag.FlagSet, args []string) error {
	var opts data.SearchOptions
	dir := flags.String("index", "catalog", "Папка индекса")
	flags.StringVar(&opts.Section, "section", "", "Раздел")
	flags.StringVar(&opts.ID, "id", "", "Точный ID GGG")
	flags.StringVar(&opts.Query, "query", "", "Подстрока ID или значений")
	page(flags, &opts.Offset, &opts.Limit)
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 {
		return errors.New(help)
	}
	result, err := data.Search(*dir, opts)
	if err != nil {
		return err
	}
	return output(result)
}

func review(flags *flag.FlagSet, args []string) error {
	from := flags.String("from", "", "Исходный индекс")
	to := flags.String("to", "", "Целевой индекс")
	var offset, limit int
	page(flags, &offset, &limit)
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *from == "" || *to == "" || flags.NArg() != 0 {
		return errors.New(help)
	}
	result, err := data.Review(*from, *to, offset, limit)
	if err != nil {
		return err
	}
	return output(result)
}

func compareBuild(flags *flag.FlagSet, args []string) error {
	from := flags.String("from", "", "Первый отчёт pob_league_review")
	to := flags.String("to", "", "Второй отчёт pob_league_review")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *from == "" || *to == "" || flags.NArg() != 0 {
		return errors.New(help)
	}
	a, err := os.ReadFile(*from)
	if err != nil {
		return err
	}
	b, err := os.ReadFile(*to)
	if err != nil {
		return err
	}
	result, err := data.CompareBuild(a, b)
	if err != nil {
		return err
	}
	return output(result)
}

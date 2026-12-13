// Команда pob2-data подготавливает и проверяет отдельный выпуск данных мастерской.
package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"

	"github.com/Hecatoncheir/pob2_data/internal/data"
)

const help = `pob2-data — данные Path of Exile 2. Запуск из корня проекта.
  verify    [--data data] [--lock release.json]
  manifest  [--data data]                        вывести версии, размеры каталогов и SHA-256
  index     [--data data] --out ПАПКА [--previous]
  compare   --from ПАПКА --to ПАПКА [--section nodes] [--query ТЕКСТ] [--details]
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
		cmd := exec.Command("python3", append([]string{"-B", "tool/prepare.py"}, args...)...)
		cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
		return cmd.Run()
	}
	return local(action, args[1:])
}

func local(action string, args []string) error {
	flags := flag.NewFlagSet(action, flag.ContinueOnError)
	if action == "compare" {
		return compare(flags, args)
	}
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
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	return enc.Encode(result)
}

# pob2_data

Текущий снимок Conquerors of Wraeclast соответствует клиенту Steam 27491293 (1.0.0c) и дереву GGG 1.0.0. [Обновление данных](docs/UPDATE.md) и [источники](docs/SOURCES.md).

Инструменты для подготовки и сравнения данных Path of Exile 2. Источники — [дерево GGG](https://github.com/grindinggear/poe2-skilltree-export) и локальная копия архивов игры. CLI и MCP работают офлайн с готовыми каталогами.

В [PoB II](https://github.com/Hecatoncheir/pob2_ui) данные уже включены. Отдельно скачивать этот репозиторий для игры или планирования сборок не нужно.

## Быстрый старт

Из корня репозитория с Go 1.27.4 соберите утилиту, проверьте контрольные суммы и найдите камень

```sh
go build -o pob2-data ./cmd/pob2-data
./pob2-data verify
./pob2-data search --section gems --query "Морозный шар"
./pob2-data compare --from history/0.5.5 --to catalog
```

В [архиве 0.5.5](history/0.5.5) есть только дерево, поэтому последний пример сравнивает только его. Для MCP укажите исполняемый файл и аргументы `mcp --root /путь/к/pob2_data`. По умолчанию сервер разрешает только чтение.

## Данные

[Манифест](release.json) фиксирует версии и контрольные суммы. В [каталоге](catalog) записи упорядочены по ID для просмотра через `git diff`. Готовые пакеты лежат в [data/engine](data/engine) и [data/ui](data/ui). Наличие камня в каталоге не гарантирует, что [движок](https://github.com/Hecatoncheir/pob2_engine) рассчитывает все его эффекты.

[CLI](docs/CLI.md) · [MCP](docs/MCP.md) · [Обновление лиги](docs/UPDATE.md) · [Интеграция](docs/INTEGRATION.md) · [Источники](docs/SOURCES.md)

Неофициальный проект. Игровые данные и изображения принадлежат Grinding Gear Games. [Лицензия MIT](LICENSE) распространяется на код проекта.

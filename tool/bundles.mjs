// Читаем только запрошенные виртуальные файлы. Сжатые данные попадают в память
// процесса, выходные файлы разрешены только внутри новой папки снимка.
import { readFileSync, realpathSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join, relative, isAbsolute, sep } from 'node:path'
import { createHash } from 'node:crypto'
import { decompressUnsafe } from 'ooz-wasm'

const [input, output] = process.argv.slice(2)
const root = realpathSync(input)
const target = realpathSync(output)
if (inside(root, target)) throw Error('Папка снимка внутри архивов клиента')
const requested = JSON.parse(readFileSync(0, 'utf8'))
const sha = data => createHash('sha256').update(data).digest('hex')

function inside(dir, path) {
  const part = relative(dir, path)
  return part !== '..' && !part.startsWith('..' + sep) && !isAbsolute(part)
}

function archive(name) {
  const path = realpathSync(join(root, name))
  if (!inside(root, path)) throw Error('Путь за пределами копии архивов')
  return readFileSync(path)
}

// MurmurHash64A для путей из индекса клиента.
function key(name) {
  const data = Buffer.from(name.toLowerCase())
  const mul = x => BigInt.asUintN(64, x * 0xc6a4a7935bd1e995n)
  const mix = x => x ^ (x >> 47n)
  let h = 0x1337b33fn ^ mul(BigInt(data.length))
  const end = data.length - data.length % 8
  for (let i = 0; i < end; i += 8) {
    h = mul(h ^ mul(mix(mul(data.readBigUInt64LE(i)))))
  }
  for (let i = end; i < data.length; i++) h ^= BigInt(data[i]) << BigInt((i - end) * 8)
  if (end < data.length) h = mul(h)
  return mix(mul(mix(h)))
}

function unpack(file, start = 0, size = file.readUInt32LE()) {
  const total = file.readUInt32LE()
  const count = file.readUInt32LE(36)
  const width = file.readUInt32LE(40)
  if (!width || width > 16777216 || count !== Math.ceil(total / width) ||
      size > 536870912 || start + size > total) throw Error('Повреждён заголовок архива')
  const result = Buffer.alloc(size)
  let offset = 60 + 4 * count
  for (let i = 0; i * width < start + size; i++) {
    const next = offset + file.readUInt32LE(60 + 4 * i)
    if (next > file.length) throw Error('Блок архива обрезан')
    const pos = i * width
    if (pos + width > start) {
      const chunk = decompressUnsafe(file.subarray(offset, next), Math.min(width, total - pos))
      const part = chunk.subarray(Math.max(0, start - pos), start + size - pos)
      result.set(part, Math.max(0, pos - start))
    }
    offset = next
  }
  return result
}

function lookup(index) {
  const names = []
  let pos = 4
  for (let i = 0; i < index.readUInt32LE(); i++) {
    const len = index.readUInt32LE(pos)
    names.push(index.toString('utf8', pos + 4, pos + 4 + len) + '.bundle.bin')
    pos += 8 + len
  }
  const keys = new Map(Object.entries(requested).map(([out, path]) => [key(path), out]))
  const count = index.readUInt32LE(pos)
  const groups = new Map()
  pos += 4
  for (let i = 0; i < count; i++, pos += 20) {
    const id = index.readBigUInt64LE(pos)
    const out = keys.get(id)
    if (!out) continue
    const name = names[index.readUInt32LE(pos + 8)]
    if (!name) throw Error('Неизвестный архив')
    if (!groups.has(name)) groups.set(name, [])
    groups.get(name).push([out, index.readUInt32LE(pos + 12), index.readUInt32LE(pos + 16)])
    keys.delete(id)
  }
  return groups
}

const bytes = archive('_.index.bin')
const groups = lookup(unpack(bytes))
const result = { index: sha(bytes), files: {} }
for (const [bundle, entries] of groups) {
  const source = archive(bundle)
  for (const [name, offset, size] of entries) {
    const data = unpack(source, offset, size)
    if (name.includes('\\') || name.split('/').some(s => !s || s === '..' || s === '.')) {
      throw Error('Недопустимый путь записи')
    }
    const path = join(output, name)
    mkdirSync(dirname(path), {recursive: true})
    writeFileSync(path, data, {flag: 'wx', mode: 0o600})
    result.files[name] = sha(data)
  }
}
console.log(JSON.stringify(result))

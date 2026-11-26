import { writeFileSync } from 'node:fs'
import { acronyms as rawAcronyms } from '../../hebrew-acronyms/data.js'
import { expand, findAcronyms, lookup, normalize, search } from '../../hebrew-acronyms/index.js'

const [dataPath, fixturesPath] = process.argv.slice(2)

const pythonString = (value) => JSON.stringify(value).replace(/[\u007f-￿]/g, (char) => char)

const dataLines = rawAcronyms.map(({ acronym, meanings }) => {
  const pairs = meanings.map(({ text, category }) => `(${pythonString(text)}, ${pythonString(category)}),`).join(' ')
  return `    (${pythonString(acronym)}, (${pairs})),`
})

writeFileSync(dataPath, `RAW_ACRONYMS = (\n${dataLines.join('\n')}\n)\n`)

const HEBREW_LETTERS = 'אבגדהוזחטיכלמנסעפצקרשת'
const PREFIXES = ['', 'ב', 'וב', 'כש', 'ולכש', 'ת']
const QUOTES = ['״', '"', '”', '׳', "'", '’', '']

const withQuote = (acronym, quote) => acronym.replace(/[״׳]/, quote)

const spellings = [
  ...rawAcronyms.slice(0, 80).flatMap(({ acronym }) => QUOTES.map((quote) => withQuote(acronym, quote))),
  'שלום', '', ' ', 'צַה״ל', 'צ.ה.ל', 'צה-ל', 'צה־ל', 'צ ה ל', 'abc', '123', 'ב', 'בב', 'ובהלמ', ' צה״ל\u00a0', '\ufeffמע״מ\u2003',
]

const words = [...rawAcronyms.flatMap(({ acronym }) => PREFIXES.map((prefix) => `${prefix}${acronym}`)), ...spellings]

const sentences = [
  'הדו״ח של רו״ח',
  'מחיר כולל מע"מ',
  'ראו "אמן"',
  'ב״ב',
  'חברה בע״מ',
  'פגישה עם המנכ״ל והסמנכ״ל בת״א',
  'לפי חז״ל, וכן הרמב״ם ורש״י',
  '"צה״ל" הודיע כי הרמטכ״ל',
  'עו״ד ורו"ח, בע”מ וכו׳',
  "וכו' וגו' עמ' מס'",
  'שירות בצה״ל, בחו״ל ובארה״ב',
  'ד״ר כהן מביה״ח',
  'נא לשלם עד סוה״ש כולל מע״מ ע״ח הלקוח',
  'text without hebrew',
  '',
  'ת״ז, ח.פ. ומס׳ טלפון',
  ...rawAcronyms.map(({ acronym }, index) => `לפני ${acronym} ואחרי ה${rawAcronyms[(index * 7 + 3) % rawAcronyms.length].acronym}.`),
]

const queries = [
  '', 'מנכ', 'מס ערך', 'צבא', 'בית', 'ראש', 'חשבון', 'ישראל', 'xyz', 'ר', 'רב', 'רבי', 'הגנה לישראל', 'ע"מ', 'מע״מ', ' מס  ערך ',
  ...[...HEBREW_LETTERS],
  ...[...HEBREW_LETTERS].flatMap((first) => ['א', 'ה', 'מ', 'ש'].map((second) => `${first}${second}`)),
]

const CATEGORY_IDS = ['army', 'torah', 'law', 'state', 'business', 'general', 'edu', 'health', 'units', 'nope']
const SEARCH_OPTIONS = [{}, { limit: 5 }, { limit: 1000 }, ...CATEGORY_IDS.map((category) => ({ category }))]

const merged = new Map()
for (const { acronym } of rawAcronyms) {
  const entry = lookup(acronym)
  merged.set(normalize(acronym), [entry.acronym, entry.meanings.map(({ text, category }) => [text, category])])
}

const fixtures = {
  entries: [...merged.entries()].map(([normalized, [acronym, meanings]]) => [normalized, acronym, meanings]),
  normalize: spellings.map((word) => [word, normalize(word)]),
  lookup: words.map((word) => {
    const entry = lookup(word)
    return entry ? [word, entry.acronym, entry.prefix, entry.meanings.length] : [word, null, '', 0]
  }),
  expand: sentences.flatMap((sentence) => ['keep', 'first'].map((ambiguous) => [sentence, ambiguous, expand(sentence, { ambiguous })])),
  find: sentences.map((sentence) => [sentence, findAcronyms(sentence).map((hit) => [hit.match, hit.index, hit.entry.acronym, hit.entry.prefix])]),
  search: queries.flatMap((query) => SEARCH_OPTIONS.map((options) => [
    query,
    options.category ?? null,
    options.limit ?? null,
    search(query, options).map((entry) => [entry.acronym, entry.meanings.length]),
  ])),
}

writeFileSync(fixturesPath, `${JSON.stringify(fixtures)}\n`)

const counts = Object.fromEntries(Object.entries(fixtures).map(([name, cases]) => [name, cases.length]))
console.log(JSON.stringify({ source: rawAcronyms.length, ...counts }))

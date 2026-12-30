// Fold the note list away on a phone
const menu = document.querySelector('.menu')
if (matchMedia('(max-width: 55rem)').matches) menu.open = false
document.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' })

// Auto unfold
// sidebar
for (const group of document.querySelectorAll('li.group > details')) {
    const key = `group-${group.dataset['name']}`
    if (localStorage.getItem(key) === 'true') group.open = true
    group.addEventListener('toggle', _ => localStorage.setItem(key, group.open))
}
// proofs
for (const proof of document.querySelectorAll('details.ltx_theorem_proof')) {
    const key = `proof-${window.location.pathname.slice(1)}-${proof.id}`
    if (localStorage.getItem(key) === 'true') proof.open = true
    proof.addEventListener('toggle', _ => localStorage.setItem(key, proof.open))
}

// Filter the sidebar
document.querySelector('#filter').addEventListener('input', e => {
    const q = e.target.value.trim().toLowerCase()
    for (const li of document.querySelectorAll('.sidebar li:not(.group)')) li.hidden = !li.textContent.toLowerCase().includes(q)
    for (const g of document.querySelectorAll('.sidebar .group')) g.hidden = !g.querySelector('li:not(.group):not([hidden])')
})

// Hover a link to another note to preview its opening, or the theorem it points at
if (matchMedia('(hover: hover)').matches) {
    const pages = new Map()
    const load = url => {
        if (!pages.has(url))
            pages.set(
                url,
                fetch(url)
                    .then(r => r.text())
                    .then(t => new DOMParser().parseFromString(t, 'text/html')),
            )
        return pages.get(url)
    }
    let box, timer
    const close = () => {
        clearTimeout(timer)
        box?.remove()
        box = null
    }
    const show = async a => {
        const href = a.getAttribute('href')
        const url = new URL(href, location.href)
        const page = await load(url.pathname)
        if (!a.matches(':hover')) return
        close()
        box = document.createElement('div')
        box.className = 'preview'
        const target = url.hash && page.getElementById(url.hash.slice(1))
        const parts = target ? [target] : [...page.querySelectorAll('.body > *')].slice(0, 2)
        box.append(page.querySelector('article h1').cloneNode(true), ...parts.map(p => p.cloneNode(true)))
        for (const el of box.querySelectorAll('[id]')) el.removeAttribute('id')
        for (const el of box.querySelectorAll('a')) el.replaceWith(...el.childNodes)
        document.body.append(box)
        const r = a.getBoundingClientRect()
        const below = r.bottom + box.offsetHeight + 12 < innerHeight
        box.style.left = Math.max(8, Math.min(r.left, innerWidth - box.offsetWidth - 16)) + scrollX + 'px'
        box.style.top = (below ? r.bottom + 6 : r.top - box.offsetHeight - 6) + scrollY + 'px'
    }
    for (const a of document.querySelectorAll('main a.note')) {
        a.addEventListener('mouseenter', () => {
            timer = setTimeout(() => show(a).catch(() => {}), 250)
        })
        a.addEventListener('mouseleave', close)
    }
}

// `site serve`: reload when a note is rebuilt
if ('live' in document.body.dataset) {
    let seen
    setInterval(async () => {
        const v = await fetch('/__version')
            .then(r => r.text())
            .catch(() => seen)
        if (seen && v !== seen) location.reload()
        seen = v
    }, 500)
}

// Print PDF
const pdfLink = document.querySelector('#print-pdf')
function printPdf(event) {
    event.preventDefault()
    document.querySelector('#pdf-frame')?.remove()

    const frame = document.createElement('iframe')
    frame.id = 'pdf-frame'
    frame.style.cssText = 'position:fixed; width:0; height:0; border:0; visibility:hidden'
    frame.onload = () => {
        try {
            frame.contentWindow.focus()
            frame.contentWindow.print()
        } catch {
            location.href = pdfLink.href
        }
    }
    frame.src = pdfLink.href
    document.body.append(frame)
}
if (pdfLink) {
    pdfLink.addEventListener('click', printPdf)
    document.addEventListener('keydown', event => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'p') printPdf(event)
    })
}

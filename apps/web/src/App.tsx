import { useMemo, useState } from 'react'

type Workflow = 'pos' | 'receiving' | 'expiry'

const medicines = [
  { name: 'Panadol 500mg', pack: '20 tablets', price: 70, stock: 44 },
  { name: 'Augmentin 625mg', pack: '6 tablets', price: 395, stock: 12 },
  { name: 'Brufen 400mg', pack: '20 tablets', price: 120, stock: 28 },
]

const expiringBatches = [
  { medicine: 'Calpol Suspension', batch: 'CP-2408', expiry: '18 Aug 2026', units: 9, value: 2250, band: '30 days' },
  { medicine: 'Rigix 10mg', batch: 'RX-1182', expiry: '09 Sep 2026', units: 18, value: 1620, band: '60 days' },
  { medicine: 'Omeprazole 20mg', batch: 'OM-8831', expiry: '21 Oct 2026', units: 30, value: 3600, band: '90 days' },
]

function PosPrototype() {
  const [query, setQuery] = useState('')
  const [cart, setCart] = useState<{ name: string; price: number; quantity: number }[]>([])
  const matches = medicines.filter((medicine) =>
    medicine.name.toLowerCase().includes(query.toLowerCase()),
  )
  const total = cart.reduce((sum, item) => sum + item.price * item.quantity, 0)

  function addMedicine(medicine: (typeof medicines)[number]) {
    setCart((current) => {
      const existing = current.find((item) => item.name === medicine.name)
      return existing
        ? current.map((item) =>
            item.name === medicine.name ? { ...item, quantity: item.quantity + 1 } : item,
          )
        : [...current, { name: medicine.name, price: medicine.price, quantity: 1 }]
    })
    setQuery('')
  }

  return (
    <section className="workspace" aria-labelledby="pos-title">
      <div className="workspace-header">
        <div>
          <p className="eyebrow">WORKFLOW PROTOTYPE 01</p>
          <h2 id="pos-title">Fast sale</h2>
          <p>Keyboard-first checkout. This prototype tests speed and clarity, not real billing.</p>
        </div>
        <span className="offline"><i /> Offline ready</span>
      </div>
      <div className="two-column">
        <div>
          <label htmlFor="medicine-search">Scan barcode or search medicine</label>
          <input
            autoFocus
            id="medicine-search"
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Try Panadol, Augmentin, Brufen…"
            value={query}
          />
          <div className="result-list">
            {(query ? matches : medicines).map((medicine) => (
              <button className="result-row" key={medicine.name} onClick={() => addMedicine(medicine)}>
                <span><strong>{medicine.name}</strong><small>{medicine.pack} · {medicine.stock} in stock</small></span>
                <b>PKR {medicine.price}</b>
              </button>
            ))}
          </div>
        </div>
        <div className="receipt">
          <h3>Current sale</h3>
          {cart.length === 0 ? <p className="empty">Add a medicine to test the checkout flow.</p> : (
            <ul>
              {cart.map((item) => <li key={item.name}><span>{item.name}<small> × {item.quantity}</small></span><b>PKR {item.price * item.quantity}</b></li>)}
            </ul>
          )}
          <div className="total"><span>Total</span><strong>PKR {total}</strong></div>
          <button className="primary" disabled={!cart.length}>Take cash &amp; print receipt</button>
          <p className="prototype-note">No transaction is stored. Record confusion, extra clicks, and checkout time during observation.</p>
        </div>
      </div>
    </section>
  )
}

function ReceivingPrototype() {
  const [posted, setPosted] = useState(false)
  return (
    <section className="workspace" aria-labelledby="receiving-title">
      <div className="workspace-header">
        <div><p className="eyebrow">WORKFLOW PROTOTYPE 02</p><h2 id="receiving-title">Receive purchase</h2><p>Capture the batch details that determine stock and expiry exposure.</p></div>
        <span className="badge">Draft GRN-0042</span>
      </div>
      <div className="form-grid">
        <label>Supplier<input defaultValue="Ahmed Medical Distributors" /></label>
        <label>Invoice number<input defaultValue="AMD-77421" /></label>
        <label>Medicine<input defaultValue="Augmentin 625mg" /></label>
        <label>Batch number<input defaultValue="AG-9831" /></label>
        <label>Expiry month<input type="month" defaultValue="2027-11" /></label>
        <label>Pack quantity<input type="number" defaultValue="12" min="1" /></label>
        <label>Bonus packs<input type="number" defaultValue="1" min="0" /></label>
        <label>Cost per pack (PKR)<input type="number" defaultValue="318" min="0" /></label>
        <label>MRP per pack (PKR)<input type="number" defaultValue="395" min="0" /></label>
      </div>
      <div className="action-bar">
        <p><strong>13 packs</strong> will enter stock, including one bonus pack.</p>
        <button className="primary" onClick={() => setPosted(true)}>Review receiving</button>
      </div>
      {posted && <div className="feedback" role="status">Review step reached. Ask whether the invoice order, labels, bonus handling, and wording match the pharmacy’s real process.</div>}
    </section>
  )
}

function ExpiryPrototype() {
  const [filter, setFilter] = useState('All')
  const visible = useMemo(() => filter === 'All' ? expiringBatches : expiringBatches.filter((batch) => batch.band === filter), [filter])
  const exposure = visible.reduce((sum, batch) => sum + batch.value, 0)
  return (
    <section className="workspace" aria-labelledby="expiry-title">
      <div className="workspace-header">
        <div><p className="eyebrow">WORKFLOW PROTOTYPE 03</p><h2 id="expiry-title">Expiry workbench</h2><p>Prioritize expiring stock by time window and money at risk.</p></div>
        <div className="metric"><span>Visible exposure</span><strong>PKR {exposure.toLocaleString()}</strong></div>
      </div>
      <div className="filters" aria-label="Expiry window">
        {['All', '30 days', '60 days', '90 days'].map((option) => <button aria-pressed={filter === option} key={option} onClick={() => setFilter(option)}>{option}</button>)}
      </div>
      <div className="expiry-table">
        <div className="table-head"><span>Medicine / batch</span><span>Expiry</span><span>Units</span><span>Value</span><span>Action</span></div>
        {visible.map((batch) => <div className="table-row" key={batch.batch}><span><strong>{batch.medicine}</strong><small>{batch.batch}</small></span><span><em>{batch.band}</em>{batch.expiry}</span><span>{batch.units}</span><span>PKR {batch.value.toLocaleString()}</span><button>Mark for return</button></div>)}
      </div>
      <p className="prototype-note">Test whether owners act on units, purchase value, retail value, or supplier-return eligibility. Do not assume the ranking.</p>
    </section>
  )
}

export function App() {
  const [workflow, setWorkflow] = useState<Workflow>('pos')
  return (
    <div className="app-shell">
      <aside>
        <div className="brand"><span>Rx</span><div><strong>PharmaIQ</strong><small>Gate 0 field prototype</small></div></div>
        <nav aria-label="Prototype workflows">
          <button className={workflow === 'pos' ? 'active' : ''} onClick={() => setWorkflow('pos')}><span>01</span> Fast sale</button>
          <button className={workflow === 'receiving' ? 'active' : ''} onClick={() => setWorkflow('receiving')}><span>02</span> Purchase receiving</button>
          <button className={workflow === 'expiry' ? 'active' : ''} onClick={() => setWorkflow('expiry')}><span>03</span> Expiry workbench</button>
        </nav>
        <div className="gate"><strong>Not production software</strong><p>Use this prototype to observe workflows. It intentionally has no API or persistence.</p></div>
      </aside>
      <main>
        <header><p>Demo Pharmacy · Lahore</p><span>Operator: Field researcher</span></header>
        {workflow === 'pos' && <PosPrototype />}
        {workflow === 'receiving' && <ReceivingPrototype />}
        {workflow === 'expiry' && <ExpiryPrototype />}
      </main>
    </div>
  )
}

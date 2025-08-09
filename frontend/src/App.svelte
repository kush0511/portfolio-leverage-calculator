<script>
  import { onMount } from 'svelte';
  import axios from 'axios';

  let loading = true;
  let error = null;
  let auth = null;
  let leverageRatio = 0;
  let totalExposure = 0;
  let netLiq = 0;
  let positions = [];
  let risk = null;

  async function load() {
    loading = true;
    error = null;
    try {
      const authResp = await axios.get('/api/auth-status');
      auth = authResp.data;

      const resp = await axios.get('/api/leverage');
      leverageRatio = resp.data.leverage_ratio;
      totalExposure = resp.data.total_exposure;
      netLiq = resp.data.net_liquidation;
      positions = resp.data.positions;
      risk = resp.data.risk_metrics;
    } catch (e) {
      error = (e && e.response && e.response.data && e.response.data.detail) || e.message || 'Failed to load data';
    } finally {
      loading = false;
    }
  }

  onMount(load);

  function fmtUsd(n) {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n);
  }

  function fmtPct(n) {
    return `${(n * 100).toFixed(1)}%`;
  }
</script>

<main>
  <header class="header">
    <h1>Portfolio Leverage</h1>
    <button class="refresh" on:click={load} aria-label="Refresh">↻ Refresh</button>
  </header>

  {#if loading}
    <div class="card">Loading…</div>
  {:else if error}
    <div class="card error">{error}</div>
    <div class="card">
      <p>Make sure you have logged into IBKR via IBeam at <a href="https://localhost:5500" target="_blank">https://localhost:5500</a>.</p>
    </div>
  {:else}
    <section class="grid">
      <div class="card kpi">
        <div class="kpi-label">Leverage Ratio</div>
        <div class="kpi-value">{fmtPct(leverageRatio)}</div>
      </div>
      <div class="card kpi">
        <div class="kpi-label">Total Exposure</div>
        <div class="kpi-value">{fmtUsd(totalExposure)}</div>
      </div>
      <div class="card kpi">
        <div class="kpi-label">Net Liquidation</div>
        <div class="kpi-value">{fmtUsd(netLiq)}</div>
      </div>
    </section>

    <section class="card">
      <h2>Positions</h2>
      <table>
        <thead>
          <tr>
            <th>Symbol</th>
            <th>Type</th>
            <th>Qty</th>
            <th>Price</th>
            <th>Delta</th>
            <th>Exposure</th>
            <th>% of Total</th>
          </tr>
        </thead>
        <tbody>
          {#each positions as p}
            <tr>
              <td>{p.symbol}</td>
              <td>{p.secType}</td>
              <td>{p.quantity}</td>
              <td>{fmtUsd(p.price)}</td>
              <td>{p.delta.toFixed(3)}</td>
              <td>{fmtUsd(p.exposure)}</td>
              <td>{p.pct.toFixed(1)}%</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </section>

    {#if risk}
      <section class="card">
        <h2>Risk Metrics</h2>
        <ul class="metrics">
          <li><strong>Positions</strong> {risk.position_count}</li>
          <li><strong>Avg Position Size</strong> {fmtUsd(risk.avg_position_size)}</li>
          <li><strong>Std Dev</strong> {fmtUsd(risk.position_size_std)}</li>
        </ul>
      </section>
    {/if}
  {/if}
</main>

<style>
  :root { color-scheme: light dark; }
  main {
    max-width: 1100px;
    margin: 2rem auto;
    padding: 0 1rem;
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, "Apple Color Emoji", "Segoe UI Emoji";
  }
  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 1rem;
  }
  .refresh {
    background: #3b82f6;
    color: white;
    border: none;
    padding: 0.5rem 0.85rem;
    border-radius: 8px;
    cursor: pointer;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 1rem;
    margin-bottom: 1rem;
  }
  .card {
    background: var(--card);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 12px;
    padding: 1rem;
    box-shadow: 0 2px 8px rgba(0,0,0,0.25);
  }
  .card.error { border-color: #ef4444; color: #fecaca; background: #2a1212; }
  .kpi { text-align: center; }
  .kpi-label { opacity: 0.8; margin-bottom: 0.25rem; }
  .kpi-value { font-size: 1.8rem; font-weight: 700; }
  table { width: 100%; border-collapse: collapse; background: var(--card); color: var(--text); }
  thead th { background: #0e1426; color: var(--text); }
  th, td { padding: 0.65rem 0.6rem; border-bottom: 1px solid rgba(255,255,255,0.06); }
  th { text-align: left; font-weight: 600; }
  tr:hover { background: rgba(255,255,255,0.03); }
  .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.5rem 1rem; padding-left: 0; list-style: none; }
</style>



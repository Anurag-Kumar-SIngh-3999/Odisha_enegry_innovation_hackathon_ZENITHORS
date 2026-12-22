import { Activity, ArrowRight, ArrowUpRight, BadgeCheck, Clock3, FilePlus2, ShieldAlert, ShieldCheck, Sparkles, Zap } from "lucide-react";
import { CATEGORY_LABELS, formatDate, formatHours, STATUS_LABELS } from "../constants.js";

function TrendChart({ monthly }) {
  const values = monthly || [];
  const maximum = Math.max(1, ...values.flatMap((item) => [item.submitted, item.resolved]));
  const width = 520;
  const chartHeight = 178;
  const points = (key) =>
    values.map((item, index) => {
      const x = values.length < 2 ? width / 2 : 18 + (index * (width - 36)) / (values.length - 1);
      const y = chartHeight - 12 - (item[key] / maximum) * (chartHeight - 34);
      return `${x},${y}`;
    }).join(" ");
  const submittedPoints = points("submitted");
  const resolvedPoints = points("resolved");
  return (
    <div className="chart-wrap">
      {values.some((item) => item.submitted || item.resolved) ? (
        <svg className="trend-chart" viewBox={`0 0 ${width} ${chartHeight}`} preserveAspectRatio="none" role="img" aria-label="Complaint submissions and resolutions by month">
          {[0, 1, 2, 3].map((line) => <line key={line} x1="0" x2={width} y1={24 + line * 42} y2={24 + line * 42} className="chart-grid" />)}
          <polyline points={submittedPoints} className="chart-line submitted-line" />
          <polyline points={resolvedPoints} className="chart-line resolved-line" />
          {values.map((item, index) => {
            const x = values.length < 2 ? width / 2 : 18 + (index * (width - 36)) / (values.length - 1);
            const y = chartHeight - 12 - (item.submitted / maximum) * (chartHeight - 34);
            const resolvedY = chartHeight - 12 - (item.resolved / maximum) * (chartHeight - 34);
            return <g key={item.month}><circle cx={x} cy={y} r="4" className="chart-point submitted-point" /><circle cx={x} cy={resolvedY} r="4" className="chart-point resolved-point" /></g>;
          })}
        </svg>
      ) : <div className="chart-empty"><span><Activity size={19} /></span><strong>Nothing to chart just yet</strong><small>As complaints come in, you’ll see a month-by-month view here.</small></div>}
      <div className="chart-months">{values.map((item) => <span key={item.month}>{item.month}</span>)}</div>
    </div>
  );
}

function CategoryBreakdown({ categories }) {
  const entries = Object.entries(categories || {}).filter(([, count]) => count > 0).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, count]) => count));
  return entries.length ? <div className="category-list">{entries.slice(0, 5).map(([category, count], index) => <div className="category-item" key={category}><div className="category-line"><span><i className={`category-dot category-dot-${index}`} />{CATEGORY_LABELS[category] || category}</span><strong>{count}</strong></div><div className="category-track"><span className={`category-fill fill-${index}`} style={{ width: `${(count / max) * 100}%` }} /></div></div>)}</div> : <div className="category-empty"><span className="category-empty-icon"><Sparkles size={19} /></span><strong>No patterns to show yet</strong><small>New complaints will help us see what people need support with.</small></div>;
}

function MetricCard({ label, value, note, icon: Icon, tone }) {
  return <article className={`metric-card metric-${tone}`}><div className="metric-top"><span className="metric-icon"><Icon size={18} /></span><span className="metric-note">{note}</span></div><strong className="metric-value">{value}</strong><span className="metric-label">{label}</span></article>;
}

export default function Dashboard({ analytics, complaints, loading, user, onFileComplaint, onSignIn, onOpenComplaint }) {
  const summary = analytics || {
    total_complaints: 0,
    resolved_complaints: 0,
    open_complaints: 0,
    at_risk_complaints: 0,
    average_resolution_hours: null,
    resolution_rate: 0,
    categories: {},
    monthly: [],
  };
  const recent = complaints.slice(0, 4);

  return (
    <>
      <section className="hero-panel">
        <div className="hero-copy"><span className="hero-label"><span className="hero-label-dot" /> ODISHA ENERGY SUPPORT</span><h1>Electricity trouble?<br /><span>We’re here to help.</span></h1><p>Tell us what’s happening. We’ll help get it to the right local service team and keep you updated.</p><div className="hero-actions"><button className="button button-primary" onClick={onFileComplaint}><FilePlus2 size={17} /> File a complaint <ArrowRight size={16} /></button><button className="text-button" onClick={user ? (recent.length ? () => onOpenComplaint(recent[0].id) : onFileComplaint) : onSignIn}>{user && !recent.length ? "Start a complaint" : "Track a complaint"} <ArrowUpRight size={16} /></button></div><div className="hero-trust"><span><BadgeCheck size={15} /> Track every update</span><span><ShieldAlert size={15} /> Safety-aware review</span></div></div>
        <div className="hero-art" aria-hidden="true"><div className="sun-disc" /><div className="art-orbit orbit-one" /><div className="art-orbit orbit-two" /><div className="art-hill hill-back" /><div className="art-hill hill-front" /><div className="art-home"><span className="home-roof" /><span className="home-body"><i /><i /><b /></span></div><div className="art-spark spark-a">✦</div><div className="art-spark spark-b">✳</div><div className="art-cloud cloud-a" /><div className="art-cloud cloud-b" /><div className="art-caption"><span className="caption-icon"><Zap size={16} fill="currentColor" /></span><span><strong>Closer to a solution</strong><small>Every complaint counts</small></span><ArrowRight size={16} /></div><span className="art-leaf leaf-a" /><span className="art-leaf leaf-b" /></div>
      </section>

      <section className="metrics-grid" aria-label="Service overview metrics">
        <MetricCard label="Complaints received" value={summary.total_complaints.toLocaleString("en-IN")} note="All-time" icon={Activity} tone="mint" />
        <MetricCard label="Resolved" value={summary.resolved_complaints.toLocaleString("en-IN")} note={`${summary.resolution_rate}% resolution`} icon={BadgeCheck} tone="peach" />
        <MetricCard label="Open cases" value={summary.open_complaints.toLocaleString("en-IN")} note="In progress" icon={Clock3} tone="lavender" />
        <MetricCard label="Need attention" value={summary.at_risk_complaints.toLocaleString("en-IN")} note="Due within 24h" icon={ShieldAlert} tone="yellow" />
      </section>

      <section className="insights-grid">
        <article className="panel trend-panel"><div className="panel-heading"><div><p className="section-kicker">A CLEARER PICTURE</p><h2>Service activity</h2><p className="panel-subtitle">Complaints received and resolved, month by month.</p></div><span className="chart-legend"><i className="legend-dot submitted" />Received <i className="legend-dot resolved" />Resolved</span></div><TrendChart monthly={summary.monthly} /></article>
        <article className="panel category-panel"><div className="panel-heading"><div><p className="section-kicker">WHAT PEOPLE NEED HELP WITH</p><h2>Complaint themes</h2></div><span className="mini-icon"><Zap size={16} /></span></div><CategoryBreakdown categories={summary.categories} /><div className="category-foot"><span>Average resolution</span><strong>{formatHours(summary.average_resolution_hours)}</strong></div><div className="category-foot cluster-foot"><span>Possible outage clusters</span><strong>{summary.outage_clusters || 0}</strong></div></article>
      </section>

      <section className="bottom-grid">
        <article className="panel recent-panel"><div className="panel-heading"><div><p className="section-kicker">STAY IN THE LOOP</p><h2>{user ? "Your recent complaints" : "Your complaints, in one place"}</h2></div>{user && complaints.length > 0 && <span className="total-tag">{complaints.length} total</span>}</div>
          {user ? recent.length ? <div className="recent-list">{recent.map((complaint) => <button className="recent-row" onClick={() => onOpenComplaint(complaint.id)} key={complaint.id}><span className="recent-bullet"><Zap size={15} /></span><span className="recent-copy"><strong>{complaint.title}</strong><small>{complaint.tracking_id} · {formatDate(complaint.created_at)}</small></span><span className={`status-pill status-${complaint.status}`}>{STATUS_LABELS[complaint.status]}</span><ArrowRight size={16} className="recent-arrow" /></button>)}</div> : <div className="recent-empty"><span><FilePlus2 size={18} /></span><p><strong>No complaints yet.</strong><br />When something’s wrong, we’re here to help.</p><button onClick={onFileComplaint}>File your first complaint <ArrowRight size={14} /></button></div> : <div className="signin-card"><span className="signin-art"><ShieldCheck size={21} /></span><div><strong>Keep an eye on your case.</strong><p>Sign in to see updates and follow your service history.</p></div><button className="button button-soft" onClick={onSignIn}>Sign in <ArrowRight size={15} /></button></div>}
        </article>
        <article className="help-card"><span className="help-icon"><ShieldAlert size={19} /></span><span className="help-kicker">A QUICK SAFETY REMINDER</span><h2>See a fallen wire?</h2><p>Keep a safe distance. Don’t touch wires or nearby objects, and contact your local electricity emergency service.</p><span className="help-decoration">Stay safe, Odisha <Zap size={15} /></span></article>
      </section>

      {loading && <span className="loading-indicator">Updating service data…</span>}
    </>
  );
}

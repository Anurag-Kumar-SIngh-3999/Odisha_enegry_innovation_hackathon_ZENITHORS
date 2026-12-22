import { useEffect, useState } from "react";
import { ArrowRight, Check, Filter, MapPin, Search, ShieldAlert, UserRound } from "lucide-react";
import { api } from "../api.js";
import ComplaintDetail from "./ComplaintDetail.jsx";
import { CATEGORY_LABELS, formatDate, INTENT_LABELS, STATUS_LABELS } from "../constants.js";

const NEXT_STATUSES = {
  received: ["under_review", "assigned", "in_progress", "resolved"],
  under_review: ["assigned", "in_progress", "resolved"],
  assigned: ["in_progress", "resolved"],
  in_progress: ["resolved"],
  resolved: ["closed", "reopened"],
  closed: ["reopened"],
  reopened: ["under_review", "assigned", "in_progress", "resolved"],
};

const PRIORITY_LABELS = {
  critical: "Safety critical",
  overdue: "Overdue",
  high: "High priority",
  due_soon: "Due soon",
  normal: "On time",
  closed: "Closed",
};

export default function StaffDesk({
  complaints,
  offices,
  officeFilter,
  onOfficeFilterChange,
  selectedComplaint,
  onSelect,
  onUpdate,
  onRefresh,
}) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [office, setOffice] = useState(selectedComplaint?.assigned_office || "");
  const [note, setNote] = useState("");
  const [assessmentCategory, setAssessmentCategory] = useState(selectedComplaint?.category || "other");
  const [assessmentUrgency, setAssessmentUrgency] = useState(selectedComplaint?.urgency || "unknown");
  const [safetyCritical, setSafetyCritical] = useState(selectedComplaint?.safety_critical || false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!selectedComplaint) return;
    setOffice(selectedComplaint.assigned_office || selectedComplaint.suggested_office);
    setAssessmentCategory(selectedComplaint.category);
    setAssessmentUrgency(selectedComplaint.urgency);
    setSafetyCritical(selectedComplaint.safety_critical);
  }, [selectedComplaint?.id, selectedComplaint?.category, selectedComplaint?.urgency, selectedComplaint?.safety_critical]);

  const filtered = complaints.filter((complaint) => {
    const matchesText = `${complaint.tracking_id} ${complaint.title} ${complaint.district} ${complaint.consumer_name}`.toLowerCase().includes(query.toLowerCase());
    const matchesFilter = filter === "all" || complaint.status === filter;
    return matchesText && matchesFilter;
  });

  async function submit(action) {
    if (!selectedComplaint) return;
    setBusy(true);
    setError("");
    try {
      const updated = action === "assign"
        ? await api.assign(selectedComplaint.id, { office, note })
        : await api.updateStatus(selectedComplaint.id, { status: action, note });
      setNote("");
      setOffice(updated.assigned_office);
      await onUpdate(updated);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveAssessment() {
    if (!selectedComplaint) return;
    setBusy(true);
    setError("");
    try {
      const updated = await api.overrideAssessment(selectedComplaint.id, {
        category: assessmentCategory,
        urgency: assessmentUrgency,
        safety_critical: safetyCritical,
        note: note || "Officer reviewed the initial assessment.",
      });
      setNote("");
      await onUpdate(updated);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="workspace-section officer-workspace">
      <div className="section-heading">
        <div><p className="section-kicker">SERVICE OPERATIONS</p><h1>Officer desk</h1><p className="section-subtitle">Review cases, route them to the right office, and keep every update on record.</p></div>
        <button className="button button-outline" onClick={onRefresh}><Filter size={16} /> Refresh cases</button>
      </div>
      <div className="officer-layout">
        <aside className="panel officer-queue">
          <div className="queue-heading"><div><p className="section-kicker">CASE QUEUE</p><h2>{officeFilter || "All offices"} <span>{filtered.length}</span></h2><small>Safety-critical and overdue cases are prioritized within each office.</small></div></div>
          <div className="queue-search"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search ID, area or title" aria-label="Search complaints" /></div>
          <select className="queue-filter" value={filter} onChange={(event) => setFilter(event.target.value)} aria-label="Filter by status"><option value="all">All statuses</option>{Object.entries(STATUS_LABELS).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select>
          <select className="queue-filter" value={officeFilter} onChange={(event) => onOfficeFilterChange(event.target.value)} aria-label="Filter by responsible office"><option value="">All offices</option>{offices.map((name) => <option value={name} key={name}>{name}</option>)}</select>
          <div className="queue-list">{filtered.map((complaint) => <button className={`queue-item ${selectedComplaint?.id === complaint.id ? "selected" : ""}`} key={complaint.id} onClick={() => { onSelect(complaint.id); setOffice(complaint.assigned_office || complaint.suggested_office); setNote(""); setError(""); }}><span className={`queue-priority priority-${complaint.priority_level}`} /> <span className="queue-item-copy"><strong>{complaint.tracking_id} · {complaint.title}</strong><small><MapPin size={12} /> {complaint.district} · {formatDate(complaint.created_at)} · {PRIORITY_LABELS[complaint.priority_level] || "Needs review"}{complaint.possible_duplicate_tracking_id ? " · Possible outage match" : ""}</small></span><ArrowRight size={15} /></button>)}{!filtered.length && <div className="queue-empty">No complaints match your search.</div>}</div>
          <div className="queue-legend"><span><i className="priority-critical" /> Safety critical</span><span><i className="priority-overdue" /> Overdue</span><span><i className="neutral-dot" /> Standard case</span></div>
        </aside>
        <div className="officer-case-panel">
          {selectedComplaint ? <>
            <div className="officer-case-heading"><div><p className="section-kicker">CASE DETAILS · {selectedComplaint.tracking_id}</p><h2>Review and update</h2></div>{selectedComplaint.safety_critical && <span className="urgent-flag"><ShieldAlert size={14} /> Safety priority</span>}</div>
            <div className="officer-identity"><span className="identity-icon"><UserRound size={18} /></span><span><strong>{selectedComplaint.consumer_name}</strong><small>{selectedComplaint.contact_phone} · {selectedComplaint.district}</small></span><span className={`status-pill status-${selectedComplaint.status}`}>{STATUS_LABELS[selectedComplaint.status]}</span></div>
            <div className="officer-complaint-summary"><span className="summary-category">{CATEGORY_LABELS[selectedComplaint.category]}</span><h3>{selectedComplaint.title}</h3><p>{selectedComplaint.description}</p><small><MapPin size={13} /> {selectedComplaint.address}, {selectedComplaint.locality}, {selectedComplaint.district} {selectedComplaint.postal_code}</small></div>
            <div className="model-review-strip">
              <div className="model-review-heading"><strong>Initial intelligence</strong><span>{selectedComplaint.model_version || "Manual review"}</span></div>
              {selectedComplaint.predicted_intent && <p className="intent-line">Intent: <strong>{INTENT_LABELS[selectedComplaint.predicted_intent] || selectedComplaint.predicted_intent}</strong>{selectedComplaint.prediction_confidence != null ? ` · ${Math.round(selectedComplaint.prediction_confidence * 100)}% model score (uncalibrated)` : ""}</p>}
              {selectedComplaint.predicted_category ? (
                <p>
                  Suggested: <strong>{CATEGORY_LABELS[selectedComplaint.predicted_category] || selectedComplaint.predicted_category}</strong>
                  {selectedComplaint.predicted_subcategory ? ` · ${selectedComplaint.predicted_subcategory}` : ""}
                  {selectedComplaint.suggested_office ? ` · ${selectedComplaint.suggested_office}` : ""}
                  {selectedComplaint.predicted_resolution_hours != null ? ` · historical median ${Math.round(selectedComplaint.predicted_resolution_hours)} hrs (${selectedComplaint.historical_sample_count.toLocaleString()} records)` : ""}
                </p>
              ) : selectedComplaint.suggested_office ? (
                <p>
                  Text category not classified. Based on the consumer-selected category: <strong>{selectedComplaint.suggested_office}</strong>
                  {selectedComplaint.predicted_resolution_hours != null ? ` · historical median ${Math.round(selectedComplaint.predicted_resolution_hours)} hrs (${selectedComplaint.historical_sample_count.toLocaleString()} records)` : ""}
                </p>
              ) : (
                <p>{selectedComplaint.classification_domain === "out_of_domain" ? "The text did not match an electricity complaint. Review the selected complaint type manually." : "No intent or historical office suggestion is available. Review the complaint manually."}</p>
              )}
              {selectedComplaint.clarifying_question && <small className="clarifying-question">Ask the consumer: {selectedComplaint.clarifying_question}</small>}
              {selectedComplaint.response_target_basis && <small>Response target: {selectedComplaint.response_target_basis}</small>}
              {selectedComplaint.possible_duplicate_tracking_id && <small className="duplicate-hint">Possible related outage: {selectedComplaint.possible_duplicate_tracking_id} · review before linking.</small>}
            </div>
            {error && <div className="form-error">{error}</div>}
            <div className="officer-actions">
              <h3>Confirm or correct assessment</h3>
              <div className="assessment-grid"><label>Category<select value={assessmentCategory} onChange={(event) => setAssessmentCategory(event.target.value)}>{Object.entries(CATEGORY_LABELS).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label><label>Urgency<select value={assessmentUrgency} onChange={(event) => setAssessmentUrgency(event.target.value)}><option value="unknown">Needs assessment</option><option value="normal">Normal</option><option value="high">High</option><option value="critical">Critical</option></select></label></div>
              <label className="safety-checkbox"><input type="checkbox" checked={safetyCritical} onChange={(event) => setSafetyCritical(event.target.checked)} /> Mark as safety-critical</label>
              <button className="button button-soft assessment-save" onClick={saveAssessment} disabled={busy}>{busy ? "Saving…" : "Save officer assessment"} <Check size={14} /></button>
              <h3>Route to an office</h3>
              <div className="inline-action"><input value={office} onChange={(event) => setOffice(event.target.value)} placeholder="e.g. Local DISCOM service office" maxLength={120} /><button className="button button-soft" onClick={() => submit("assign")} disabled={busy || !office.trim()}>{busy ? "Saving…" : "Assign"} <ArrowRight size={14} /></button></div>
              <h3>Record an update</h3>
              <label className="officer-note-label">Officer note<textarea rows={3} value={note} onChange={(event) => setNote(event.target.value)} placeholder="Add a brief update for the complaint record…" maxLength={500} /></label>
              <div className="inline-action"><select value="" onChange={(event) => event.target.value && submit(event.target.value)} disabled={busy}><option value="">Select next status</option>{(NEXT_STATUSES[selectedComplaint.status] || []).map((status) => <option value={status} key={status}>{STATUS_LABELS[status]}</option>)}</select><span className="audit-hint"><Check size={14} /> Changes are recorded in the case timeline.</span></div>
            </div>
            <div className="officer-timeline"><ComplaintDetail complaint={selectedComplaint} onBack={() => onSelect(null)} /></div>
          </> : <div className="empty-panel officer-empty"><span className="empty-icon"><ShieldAlert size={24} /></span><h2>Select a complaint</h2><p>Choose a case from the queue to review details and take action.</p></div>}
        </div>
      </div>
    </section>
  );
}

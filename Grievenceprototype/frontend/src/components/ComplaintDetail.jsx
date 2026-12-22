import { ArrowLeft, Check, Clock3, FileText, MapPin, ShieldAlert } from "lucide-react";
import { CATEGORY_LABELS, formatDate, formatHours, INTENT_LABELS, STATUS_LABELS } from "../constants.js";

const EVENT_LABELS = {
  submitted: "Complaint registered",
  nlp_decision: "Initial assessment",
  status_changed: "Status updated",
  assigned: "Assigned to service office",
  attachment_added: "Supporting file added",
  officer_override: "Officer review",
};

export default function ComplaintDetail({ complaint, onBack }) {
  return (
    <section className="detail-view">
      <button className="back-link" onClick={onBack}><ArrowLeft size={16} /> All my complaints</button>
      <div className="detail-top panel">
        <div className="detail-title-row"><div><p className="section-kicker">TRACKING ID · {complaint.tracking_id}</p><h1>{complaint.title}</h1></div><span className={`status-pill status-${complaint.status}`}>{STATUS_LABELS[complaint.status]}</span></div>
        <p className="detail-description">{complaint.description}</p>
        <div className="detail-meta"><span><Clock3 size={15} /> Filed {formatDate(complaint.created_at)}</span><span><MapPin size={15} /> {complaint.locality}, {complaint.district}</span><span><FileText size={15} /> {CATEGORY_LABELS[complaint.category] || complaint.category}</span></div>
      </div>
      <div className="detail-columns">
        <section className="panel timeline-panel"><div className="panel-heading"><div><p className="section-kicker">KEEPING YOU IN THE LOOP</p><h2>Complaint journey</h2></div><span className="timeline-count">{complaint.events?.length || 0} updates</span></div>
          {complaint.events?.length ? <div className="timeline">{[...complaint.events].reverse().map((event, index) => <div className="timeline-item" key={`${event.event_type}-${event.created_at}-${index}`}><span className={`timeline-marker ${index === 0 ? "current" : ""}`}>{index === 0 ? <Check size={13} /> : null}</span><div className="timeline-copy"><strong>{EVENT_LABELS[event.event_type] || event.event_type.replaceAll("_", " ")}</strong>{event.to_value && <small>{event.event_type === "status_changed" ? STATUS_LABELS[event.to_value] || event.to_value : event.event_type === "assigned" ? event.to_value : event.event_type === "nlp_decision" ? "Awaiting officer review" : event.to_value}</small>}{event.note && <p>{event.note}</p>}<time>{formatDate(event.created_at, { hour: "numeric", minute: "2-digit" })}</time></div></div>)}</div> : <p className="muted-copy">Updates will appear here when the service team reviews your complaint.</p>}
        </section>
        <aside className="detail-side">
          <div className="panel detail-info"><p className="section-kicker">SERVICE DETAILS</p><h3>At a glance</h3><dl><div><dt>{complaint.assigned_office ? "Assigned office" : "Suggested office"}</dt><dd>{complaint.assigned_office || complaint.suggested_office || "To be assigned"}</dd></div><div><dt>Response target</dt><dd>{formatDate(complaint.response_due_at)}</dd></div><div><dt>Category</dt><dd>{CATEGORY_LABELS[complaint.category] || complaint.category}</dd></div>{complaint.predicted_intent && <div><dt>Suggested issue</dt><dd>{INTENT_LABELS[complaint.predicted_intent] || complaint.predicted_intent}{complaint.prediction_confidence != null ? ` · ${Math.round(complaint.prediction_confidence * 100)}% score` : ""}</dd></div>}<div><dt>Historical median, not a promise</dt><dd>{formatHours(complaint.predicted_resolution_hours)}{complaint.historical_sample_count ? ` · based on ${complaint.historical_sample_count.toLocaleString()} records` : ""}</dd></div></dl>{complaint.clarifying_question && <p className="clarifying-question">We may need to ask: {complaint.clarifying_question}</p>}{complaint.deadline_breached && <div className="deadline-alert"><ShieldAlert size={16} /> This complaint needs attention.</div>}</div>
          {complaint.attachments?.length > 0 && <div className="panel detail-info"><p className="section-kicker">YOUR FILES</p><h3>Attachments</h3>{complaint.attachments.map((file) => <p className="attachment-name" key={file.original_name}><FileText size={15} /> {file.original_name}</p>)}</div>}
          {complaint.safety_critical && <div className="safety-note"><ShieldAlert size={17} /><p><strong>Priority safety review</strong><br />This case has been marked for urgent officer attention.</p></div>}
        </aside>
      </div>
    </section>
  );
}

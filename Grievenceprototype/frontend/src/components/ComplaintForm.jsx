import { useState } from "react";
import { ArrowLeft, ArrowRight, Camera, Check, FileText, LoaderCircle, MapPin, ShieldAlert, UploadCloud, X } from "lucide-react";
import { CATEGORY_LABELS } from "../constants.js";

const INITIAL_FORM = {
  title: "",
  description: "",
  category: "other",
  subcategory: "",
  consumer_name: "",
  contact_phone: "",
  district: "",
  locality: "",
  address: "",
  postal_code: "",
};

export default function ComplaintForm({ onCancel, onSubmit }) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [file, setFile] = useState(null);
  const [fileError, setFileError] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locationMessage, setLocationMessage] = useState("");
  const [locationError, setLocationError] = useState("");

  function update(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  function selectFile(event) {
    const selected = event.target.files?.[0];
    setFileError("");
    if (!selected) return;
    if (selected.size > 10 * 1024 * 1024) {
      setFileError("Please choose a file smaller than 10 MB.");
      event.target.value = "";
      return;
    }
    if (!["image/jpeg", "image/png", "image/webp", "application/pdf"].includes(selected.type)) {
      setFileError("Choose a JPG, PNG, WebP image or PDF document.");
      event.target.value = "";
      return;
    }
    setFile(selected);
  }

  async function useCurrentLocation() {
    setLocationMessage("");
    setLocationError("");
    if (!navigator.geolocation) {
      setLocationError("Location access is not available in this browser. Enter your location manually.");
      return;
    }
    if (!window.isSecureContext) {
      setLocationError("Location access requires HTTPS or localhost. Enter your location manually.");
      return;
    }

    setLocating(true);
    try {
      const position = await new Promise((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(
          resolve,
          (geolocationError) => {
            const messages = {
              1: "Location permission was denied. You can enter your location manually.",
              2: "Your location could not be determined. Check your device settings or enter it manually.",
              3: "Location lookup timed out. Try again or enter your location manually.",
            };
            reject(new Error(messages[geolocationError.code] || "Could not access your location. Enter it manually."));
          },
          { enableHighAccuracy: false, timeout: 15000, maximumAge: 60000 },
        );
      });

      const params = new URLSearchParams({
        format: "jsonv2",
        lat: String(position.coords.latitude),
        lon: String(position.coords.longitude),
        zoom: "18",
        addressdetails: "1",
      });
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), 10000);
      let response;
      try {
        response = await fetch(`https://nominatim.openstreetmap.org/reverse?${params}`, {
          headers: { Accept: "application/json" },
          signal: controller.signal,
        });
      } catch (requestError) {
        if (requestError.name === "AbortError") {
          throw new Error("Address lookup timed out. Try again or enter your location manually.");
        }
        throw new Error("Address lookup is unavailable. Check your connection or enter your location manually.");
      } finally {
        window.clearTimeout(timeout);
      }
      if (!response.ok) {
        throw new Error("Address lookup is temporarily unavailable. Enter your location manually.");
      }

      const result = await response.json();
      const address = result.address || {};
      const updates = {
        district: address.state_district || address.county || address.district || address.city_district,
        locality: address.suburb || address.neighbourhood || address.village || address.town || address.city || address.hamlet,
        address: [address.house_number, address.road].filter(Boolean).join(" ") || result.display_name?.slice(0, 240),
        postal_code: address.postcode,
      };
      const detectedFields = Object.fromEntries(
        Object.entries(updates).filter(([, value]) => typeof value === "string" && value.trim()),
      );
      if (!Object.keys(detectedFields).length) {
        throw new Error("No address details were found for this location. Enter them manually.");
      }

      setForm((current) => ({ ...current, ...detectedFields }));
      setLocationMessage(
        Object.keys(detectedFields).length === Object.keys(updates).length
          ? "Location detected. Review the filled fields; you can edit them before submitting."
          : "Some location details were not available. Review the filled fields and complete any missing information.",
      );
    } catch (locationLookupError) {
      setLocationError(locationLookupError.message);
    } finally {
      setLocating(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const complaint = await onSubmit(form, file);
      if (!complaint) return;
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="form-page">
      <button className="back-link" onClick={onCancel}><ArrowLeft size={16} /> Back to overview</button>
      <div className="form-intro">
        <span className="section-kicker">WE’RE HERE TO HELP</span>
        <h1>Tell us what happened.</h1>
        <p>Share a few details so your local service team can understand and respond.</p>
      </div>
      <div className="form-layout">
        <form className="complaint-form panel" onSubmit={submit}>
          {error && <div className="form-error">{error}</div>}
          <div className="form-section-title"><span className="number-badge">01</span><div><h2>Your concern</h2><p>Describe the electricity issue you are experiencing.</p></div></div>
          <label>Short title<input name="title" value={form.title} onChange={update} placeholder="e.g. Power cut in our neighbourhood" required maxLength={140} /></label>
          <label>Complaint type<select name="category" value={form.category} onChange={update}>{Object.entries(CATEGORY_LABELS).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label>
          <label>What happened?<textarea name="description" value={form.description} onChange={update} placeholder="Tell us when the issue started and how it is affecting you…" rows={5} required maxLength={5000} /><span className="field-hint">{form.description.length}/5000 characters</span></label>

          <div className="form-section-title section-spaced"><span className="number-badge">02</span><div><h2>Where can we find you?</h2><p>Your location helps the right local team respond.</p></div></div>
          <div className="location-lookup">
            <button className="button button-outline location-button" type="button" onClick={useCurrentLocation} disabled={locating}>
              {locating ? <LoaderCircle size={15} className="location-spinner" /> : <MapPin size={15} />}
              {locating ? "Finding your location…" : "Use my current location"}
            </button>
            <p className="location-privacy">Your browser will ask permission. Coordinates are sent to <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> for address lookup only and are not saved with your complaint. Review the detected details before submitting.</p>
            {locationMessage && <p className="location-message" role="status">{locationMessage}</p>}
            {locationError && <p className="field-error location-error" role="alert">{locationError}</p>}
          </div>
          <div className="form-grid">
            <label>District<input name="district" value={form.district} onChange={update} placeholder="e.g. Khordha" required maxLength={80} /></label>
            <label>Locality or village<input name="locality" value={form.locality} onChange={update} placeholder="Area name" required maxLength={120} /></label>
          </div>
          <label>Full address<input name="address" value={form.address} onChange={update} placeholder="House number, street, landmark" required maxLength={240} /></label>
          <div className="form-grid">
            <label>PIN code<input name="postal_code" inputMode="numeric" pattern="[0-9]{6}" value={form.postal_code} onChange={update} placeholder="6-digit PIN code" required /></label>
            <label>Contact phone<input name="contact_phone" type="tel" inputMode="tel" value={form.contact_phone} onChange={update} placeholder="+91 98765 43210" required /></label>
          </div>
          <label>Your name<input name="consumer_name" value={form.consumer_name} onChange={update} placeholder="Name for the service team" required maxLength={120} /></label>

          <div className="form-section-title section-spaced"><span className="number-badge">03</span><div><h2>Add a photo or document <span className="optional-label">optional</span></h2><p>A picture can help the team understand the issue faster.</p></div></div>
          <label className="upload-zone">
            <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" onChange={selectFile} />
            {file ? <><span className="upload-icon uploaded"><Check size={21} /></span><strong>{file.name}</strong><small>{(file.size / 1024 / 1024).toFixed(2)} MB · Ready to attach</small><span className="remove-file" onClick={(event) => { event.preventDefault(); setFile(null); }}>Remove file <X size={13} /></span></> : <><span className="upload-icon"><UploadCloud size={21} /></span><strong>Tap to add a file</strong><small>Photo or PDF · Up to 10 MB</small></>}
          </label>
          {fileError && <p className="field-error">{fileError}</p>}

          <div className="form-footer"><span><ShieldAlert size={16} /> New complaints are reviewed by a service officer.</span><button className="button button-primary" disabled={submitting}>{submitting ? "Submitting…" : "Submit complaint"} <ArrowRight size={16} /></button></div>
        </form>
        <aside className="form-aside">
          <div className="aside-card location-card"><span className="aside-icon"><MapPin size={19} /></span><h3>Location matters</h3><p>Your district and address help us connect this request with the right local service team.</p><div className="map-illustration"><div className="map-road road-one" /><div className="map-road road-two" /><div className="map-pin"><MapPin size={20} fill="currentColor" /></div><span className="map-label">ODISHA</span></div></div>
          <div className="aside-card"><span className="aside-icon peach"><FileText size={19} /></span><h3>What happens next?</h3><ul className="next-steps"><li><span>1</span><div><strong>We register your concern</strong><small>You’ll get a unique tracking ID.</small></div></li><li><span>2</span><div><strong>A service officer reviews it</strong><small>The right local team is identified.</small></div></li><li><span>3</span><div><strong>Follow updates in your account</strong><small>See status changes as they happen.</small></div></li></ul></div>
          <div className="safety-note"><Camera size={17} /><p><strong>Safety first</strong><br />Stay clear of damaged wires or electrical equipment. Contact your local emergency service if there is immediate danger.</p></div>
        </aside>
      </div>
    </section>
  );
}

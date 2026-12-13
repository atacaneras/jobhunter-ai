import { useState } from "react";

export default function TagField({
  label,
  placeholder,
  values,
  onChange,
}: {
  label: string;
  placeholder: string;
  values: string[];
  onChange: (values: string[]) => void;
}) {
  const [draft, setDraft] = useState("");

  function addValue() {
    const value = draft.trim();
    if (!value || values.some((item) => item.toLowerCase() === value.toLowerCase())) {
      return;
    }

    onChange([...values, value]);
    setDraft("");
  }

  return (
    <div className="profile-field">
      <label>{label}</label>
      <div className="tag-input-row">
        <input
          value={draft}
          placeholder={placeholder}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              addValue();
            }
          }}
        />
        <button type="button" className="add-tag-button" onClick={addValue}>
          Ekle
        </button>
      </div>

      {values.length > 0 && (
        <div className="tag-list">
          {values.map((value) => (
            <span className="tag" key={value}>
              {value}
              <button
                type="button"
                aria-label={`${value} sil`}
                onClick={() => onChange(values.filter((item) => item !== value))}
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

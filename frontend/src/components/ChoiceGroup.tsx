import { useState } from "react";

export default function ChoiceGroup({
  label,
  options,
  values,
  onChange,
}: {
  label: string;
  options: string[];
  values: string[];
  onChange: (values: string[]) => void;
}) {
  function toggle(option: string) {
    onChange(
      values.includes(option)
        ? values.filter((value) => value !== option)
        : [...values, option]
    );
  }

  return (
    <div className="profile-field">
      <label>{label}</label>
      <div className="choice-list">
        {options.map((option) => (
          <button
            type="button"
            key={option}
            className={`choice-chip ${values.includes(option) ? "selected" : ""}`}
            onClick={() => toggle(option)}
          >
            {values.includes(option) && <span>✓ </span>}
            {option}
          </button>
        ))}
      </div>
    </div>
  );
}

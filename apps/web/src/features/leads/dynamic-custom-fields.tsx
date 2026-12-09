"use client";

import * as React from "react";

import { Input } from "@/components/primitives/input";
import { Label } from "@/components/primitives/label";
import { Select } from "@/components/primitives/select";
import type { CurrencyFieldValue, CustomFieldDefinition } from "@/types/api";

export type CustomFieldDraftMap = Record<string, unknown>;

export function buildCustomFieldDraft(
  definitions: CustomFieldDefinition[],
  initialValues?: Record<string, unknown>
): CustomFieldDraftMap {
  const draft: CustomFieldDraftMap = {};
  for (const def of definitions) {
    const existing = initialValues?.[def.field_key];
    if (existing !== undefined && existing !== null) {
      draft[def.field_key] = existing;
      continue;
    }
    if (def.field_type === "boolean") {
      draft[def.field_key] = false;
    } else if (def.field_type === "multi_select") {
      draft[def.field_key] = [];
    } else if (def.field_type === "currency") {
      draft[def.field_key] = { amount: "", currency: "USD" };
    } else {
      draft[def.field_key] = "";
    }
  }
  return draft;
}

export function serializeCustomFieldDraft(
  definitions: CustomFieldDefinition[],
  draft: CustomFieldDraftMap,
  isCreate: boolean
): Record<string, unknown> | undefined {
  const activeDefs = definitions.filter((d) => d.status === "active");
  if (activeDefs.length === 0) {
    return undefined;
  }
  const result: Record<string, unknown> = {};
  for (const def of activeDefs) {
    const raw = draft[def.field_key];
    if (def.field_type === "boolean") {
      result[def.field_key] = Boolean(raw);
      continue;
    }
    if (def.field_type === "multi_select") {
      const list = Array.isArray(raw) ? raw : [];
      if (list.length > 0) {
        result[def.field_key] = list;
      } else if (!isCreate) {
        result[def.field_key] = null;
      }
      continue;
    }
    if (def.field_type === "currency") {
      const val = raw as Partial<CurrencyFieldValue> | undefined;
      const amount = (val?.amount ?? "").toString().trim();
      const currency = (val?.currency ?? "").toString().trim().toUpperCase();
      if (amount) {
        result[def.field_key] = { amount, currency: currency || "USD" };
      } else if (!isCreate) {
        result[def.field_key] = null;
      }
      continue;
    }
    if (def.field_type === "integer") {
      const strVal = (raw ?? "").toString().trim();
      if (strVal) {
        const num = Number(strVal);
        result[def.field_key] = Number.isInteger(num) ? num : strVal;
      } else if (!isCreate) {
        result[def.field_key] = null;
      }
      continue;
    }
    const textVal = (raw ?? "").toString().trim();
    if (textVal) {
      result[def.field_key] = textVal;
    } else if (!isCreate) {
      result[def.field_key] = null;
    }
  }
  return Object.keys(result).length > 0 ? result : undefined;
}

export function formatCustomFieldDisplay(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (Array.isArray(value)) {
    return value.length > 0 ? value.join(", ") : "—";
  }
  if (typeof value === "object") {
    const maybeCurrency = value as Partial<CurrencyFieldValue>;
    if (maybeCurrency.amount !== undefined && maybeCurrency.currency) {
      return `${maybeCurrency.currency} ${maybeCurrency.amount}`;
    }
    return JSON.stringify(value);
  }
  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }
  return String(value);
}

interface DynamicCustomFieldsProps {
  definitions: CustomFieldDefinition[];
  values: CustomFieldDraftMap;
  onChange: (fieldKey: string, value: unknown) => void;
  idPrefix: string;
}

export function DynamicCustomFields({
  definitions,
  values,
  onChange,
  idPrefix,
}: DynamicCustomFieldsProps) {
  const activeDefs = definitions.filter((d) => d.status === "active");
  if (activeDefs.length === 0) {
    return null;
  }

  return (
    <div className="space-y-3 rounded-lg border border-border bg-muted/20 p-3">
      <p className="text-xs font-medium text-muted-foreground">
        Custom Fields
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        {activeDefs.map((def) => {
          const inputId = `${idPrefix}-cf-${def.field_key}`;
          const current = values[def.field_key];

          if (def.field_type === "boolean") {
            return (
              <div key={def.id} className="flex items-center gap-2 pt-5">
                <input
                  id={inputId}
                  type="checkbox"
                  checked={Boolean(current)}
                  onChange={(e) => onChange(def.field_key, e.target.checked)}
                  className="h-4 w-4 rounded border border-input"
                />
                <Label htmlFor={inputId}>{def.label}</Label>
              </div>
            );
          }

          if (def.field_type === "single_select") {
            return (
              <div key={def.id} className="space-y-1">
                <Label htmlFor={inputId}>
                  {def.label}
                  {def.is_required ? " *" : ""}
                </Label>
                <Select
                  id={inputId}
                  value={typeof current === "string" ? current : ""}
                  onChange={(e) => onChange(def.field_key, e.target.value)}
                  required={def.is_required}
                >
                  <option value="">Select option</option>
                  {(def.options ?? []).map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </Select>
              </div>
            );
          }

          if (def.field_type === "multi_select") {
            const selected = Array.isArray(current)
              ? (current as string[])
              : [];
            return (
              <div key={def.id} className="space-y-1 sm:col-span-2">
                <Label>
                  {def.label}
                  {def.is_required ? " *" : ""}
                </Label>
                <div className="flex flex-wrap gap-3 rounded-md border border-input bg-background p-2">
                  {(def.options ?? []).map((opt) => {
                    const checked = selected.includes(opt);
                    return (
                      <label
                        key={opt}
                        className="flex items-center gap-1.5 text-xs"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            const next = e.target.checked
                              ? [...selected, opt]
                              : selected.filter((item) => item !== opt);
                            onChange(def.field_key, next);
                          }}
                        />
                        <span>{opt}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            );
          }

          if (def.field_type === "currency") {
            const cVal = (current as Partial<CurrencyFieldValue>) ?? {};
            return (
              <div key={def.id} className="space-y-1">
                <Label htmlFor={inputId}>
                  {def.label}
                  {def.is_required ? " *" : ""}
                </Label>
                <div className="flex gap-2">
                  <Input
                    id={inputId}
                    type="text"
                    inputMode="decimal"
                    placeholder="Amount"
                    value={cVal.amount ?? ""}
                    onChange={(e) =>
                      onChange(def.field_key, {
                        amount: e.target.value,
                        currency: cVal.currency ?? "USD",
                      })
                    }
                    required={def.is_required}
                  />
                  <Input
                    aria-label={`${def.label} currency`}
                    type="text"
                    maxLength={3}
                    placeholder="USD"
                    value={cVal.currency ?? "USD"}
                    onChange={(e) =>
                      onChange(def.field_key, {
                        amount: cVal.amount ?? "",
                        currency: e.target.value.toUpperCase(),
                      })
                    }
                    className="w-20 uppercase"
                  />
                </div>
              </div>
            );
          }

          if (def.field_type === "long_text") {
            return (
              <div key={def.id} className="space-y-1 sm:col-span-2">
                <Label htmlFor={inputId}>
                  {def.label}
                  {def.is_required ? " *" : ""}
                </Label>
                <textarea
                  id={inputId}
                  rows={2}
                  value={typeof current === "string" ? current : ""}
                  onChange={(e) => onChange(def.field_key, e.target.value)}
                  required={def.is_required}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </div>
            );
          }

          const htmlType =
            def.field_type === "date"
              ? "date"
              : def.field_type === "email"
                ? "email"
                : def.field_type === "url"
                  ? "url"
                  : def.field_type === "integer"
                    ? "number"
                    : "text";

          return (
            <div key={def.id} className="space-y-1">
              <Label htmlFor={inputId}>
                {def.label}
                {def.is_required ? " *" : ""}
              </Label>
              <Input
                id={inputId}
                type={htmlType}
                value={
                  current !== null && current !== undefined
                    ? String(current)
                    : ""
                }
                onChange={(e) => onChange(def.field_key, e.target.value)}
                required={def.is_required}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}

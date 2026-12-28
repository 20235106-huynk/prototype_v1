"use client";

/** Ô nhập cho mạch điện: phần tử nối tiếp và cụm nhánh song song. */
import React from "react";
import type { CircuitComponent } from "@lecture/design-system";
import { Button } from "@/ui";
import type { CircuitForm } from "../figure-form";
import { SelectField, TextField } from "./FieldControl";

const COMPONENT_OPTIONS: { value: CircuitComponent["type"]; label: string }[] = [
  { value: "source", label: "Nguồn điện" },
  { value: "resistor", label: "Điện trở" },
  { value: "capacitor", label: "Tụ điện" },
  { value: "lamp", label: "Đèn" },
  { value: "switch", label: "Công tắc" },
  { value: "ammeter", label: "Ampe kế" },
  { value: "voltmeter", label: "Vôn kế" },
];

function ComponentRow({
  component,
  prefix,
  errors,
  onChange,
  onRemove,
}: {
  component: CircuitComponent;
  prefix: string;
  errors: Record<string, string>;
  onChange: (next: CircuitComponent) => void;
  onRemove?: () => void;
}) {
  return (
    <div className="grid grid-cols-[8.5rem_1fr_auto] items-start gap-2">
      <SelectField
        label="Loại"
        value={component.type}
        options={COMPONENT_OPTIONS}
        error={errors[`${prefix}.type`]}
        onChange={(type) => onChange({ ...component, type })}
      />
      <TextField
        label="Tên và trị số"
        placeholder="R1 = 10 Ω"
        value={component.label}
        error={errors[`${prefix}.label`]}
        onChange={(label) => onChange({ ...component, label })}
      />
      {onRemove ? (
        <Button type="button" variant="ghost" size="sm" className="mt-5" onClick={onRemove}>
          Bỏ
        </Button>
      ) : (
        <span />
      )}
    </div>
  );
}

export function CircuitFields({
  form,
  errors,
  onChange,
}: {
  form: CircuitForm;
  errors: Record<string, string>;
  onChange: (next: CircuitForm) => void;
}) {
  const setLoop = (loop: CircuitForm["loop"]) => onChange({ ...form, loop });

  const updateGroup = (
    idx: number,
    fn: (branches: CircuitComponent[][]) => CircuitComponent[][]
  ) =>
    setLoop(
      form.loop.map((it, i) => (i === idx && "branches" in it ? { branches: fn(it.branches) } : it))
    );

  function moveItem(idx: number, delta: -1 | 1) {
    const target = idx + delta;
    if (target < 0 || target >= form.loop.length) return;
    const next = [...form.loop];
    [next[idx], next[target]] = [next[target], next[idx]];
    setLoop(next);
  }

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-medium text-fg-secondary">Các phần tử mắc nối tiếp</span>
        <div className="flex gap-1.5">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={form.loop.length >= 8}
            onClick={() => setLoop([...form.loop, { type: "resistor", label: "" }])}
          >
            + Linh kiện
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={form.loop.length >= 8}
            onClick={() =>
              setLoop([
                ...form.loop,
                {
                  branches: [
                    [{ type: "resistor", label: "" }],
                    [{ type: "resistor", label: "" }],
                  ],
                },
              ])
            }
          >
            + Cụm song song
          </Button>
        </div>
      </div>

      {form.loop.map((item, idx) => (
        <div key={idx} className="space-y-2 rounded-lg border border-border bg-canvas p-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-fg-muted">
              {"branches" in item ? `Cụm song song #${idx + 1}` : `Phần tử #${idx + 1}`}
            </span>
            <div className="flex gap-1">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={idx === 0}
                onClick={() => moveItem(idx, -1)}
              >
                Lên
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={idx === form.loop.length - 1}
                onClick={() => moveItem(idx, 1)}
              >
                Xuống
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={form.loop.length <= 2}
                onClick={() => setLoop(form.loop.filter((_, i) => i !== idx))}
              >
                Bỏ
              </Button>
            </div>
          </div>

          {"branches" in item ? (
            <div className="space-y-2 border-l-2 border-border pl-2">
              {item.branches.map((branch, bIdx) => (
                <div key={bIdx} className="space-y-1.5 rounded bg-canvas-subtle p-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-fg-muted">Nhánh {bIdx + 1}</span>
                    <div className="flex gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={branch.length >= 4}
                        onClick={() =>
                          updateGroup(idx, (bs) =>
                            bs.map((b, i) =>
                              i === bIdx ? [...b, { type: "resistor" as const, label: "" }] : b
                            )
                          )
                        }
                      >
                        + Linh kiện
                      </Button>
                      {item.branches.length > 2 && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() =>
                            updateGroup(idx, (bs) => bs.filter((_, i) => i !== bIdx))
                          }
                        >
                          Bỏ nhánh
                        </Button>
                      )}
                    </div>
                  </div>
                  {branch.map((comp, cIdx) => (
                    <ComponentRow
                      key={cIdx}
                      component={comp}
                      prefix={`loop.${idx}.branches.${bIdx}.${cIdx}`}
                      errors={errors}
                      onChange={(nextComp) =>
                        updateGroup(idx, (bs) =>
                          bs.map((b, i) =>
                            i === bIdx ? b.map((c, j) => (j === cIdx ? nextComp : c)) : b
                          )
                        )
                      }
                      onRemove={
                        branch.length > 1
                          ? () =>
                              updateGroup(idx, (bs) =>
                                bs.map((b, i) =>
                                  i === bIdx ? b.filter((_, j) => j !== cIdx) : b
                                )
                              )
                          : undefined
                      }
                    />
                  ))}
                </div>
              ))}
              {item.branches.length < 4 && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    updateGroup(idx, (bs) => [...bs, [{ type: "resistor" as const, label: "" }]])
                  }
                >
                  + Thêm nhánh
                </Button>
              )}
            </div>
          ) : (
            <ComponentRow
              component={item}
              prefix={`loop.${idx}`}
              errors={errors}
              onChange={(nextComp) =>
                setLoop(form.loop.map((it, i) => (i === idx ? nextComp : it)))
              }
            />
          )}
        </div>
      ))}
      {errors.loop && <p className="text-xs text-danger">{errors.loop}</p>}
    </div>
  );
}

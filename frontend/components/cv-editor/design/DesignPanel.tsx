"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { SegmentedControl } from "@/components/cv-editor/shared/SegmentedControl";
import { useCvEditor } from "@/hooks/useCvEditor";
import { useToast } from "@/hooks/useToast";
import { cvImproveService, type StyleUpdate } from "@/services/cvImprove";
import { ApiError } from "@/types";
import type { CvSectionKey, DesignSettings } from "@/types/cv";
import type { AtsLevel, ContrastCheck, StyleCatalog } from "@/types/cvImprove";
import styles from "./DesignPanel.module.css";

// Regroupement des changements : sans lui, chaque cran de curseur créerait sa
// propre version et l'historique deviendrait inutilisable.
const GROUPING_DELAY_MS = 3000;

const ATS_CLASS: Record<AtsLevel, string> = {
  safe: styles.atsSafe,
  ok: styles.atsOk,
  risk: styles.atsRisk,
};

const ATS_LABEL: Record<AtsLevel, string> = {
  safe: "ATS ✓✓",
  ok: "ATS ✓",
  risk: "ATS ⚠",
};

function AtsBadge({ level }: { level: AtsLevel }) {
  return <span className={[styles.ats, ATS_CLASS[level]].join(" ")}>{ATS_LABEL[level]}</span>;
}

/** Vignette schématique d'une mise en page, dessinée plutôt que décrite. */
function LayoutThumb({ layout }: { layout: string }) {
  const bar = "var(--color-text-muted)";
  const accent = "var(--color-primary)";
  return (
    <svg className={styles.layoutThumb} viewBox="0 0 100 58" role="img" aria-hidden="true">
      {layout === "sidebar" ? <rect x="0" y="0" width="30" height="58" fill={accent} opacity="0.25" /> : null}
      {layout === "header_band" ? <rect x="0" y="0" width="100" height="14" fill={accent} opacity="0.3" /> : null}
      {layout === "single" || layout === "header_band"
        ? [0, 1, 2, 3, 4].map((row) => (
            <rect
              key={row}
              x="10"
              y={(layout === "header_band" ? 20 : 8) + row * 8}
              width={row % 2 === 0 ? 80 : 62}
              height="4"
              fill={bar}
              opacity="0.35"
            />
          ))
        : null}
      {layout === "two_column"
        ? [0, 1, 2, 3, 4].map((row) => (
            <g key={row}>
              <rect x="6" y={8 + row * 8} width="52" height="4" fill={bar} opacity="0.35" />
              {row < 4 ? <rect x="64" y={8 + row * 8} width="30" height="4" fill={bar} opacity="0.22" /> : null}
            </g>
          ))
        : null}
      {layout === "sidebar"
        ? [0, 1, 2, 3, 4].map((row) => (
            <g key={row}>
              <rect x="5" y={9 + row * 8} width="20" height="4" fill={bar} opacity="0.3" />
              <rect x="36" y={9 + row * 8} width={row % 2 === 0 ? 58 : 42} height="4" fill={bar} opacity="0.35" />
            </g>
          ))
        : null}
    </svg>
  );
}

/**
 * Bouton 1 — Design. Aucun appel à l'assistant : le candidat choisit dans un
 * catalogue et voit l'effet immédiatement sur l'aperçu affiché en dessous.
 *
 * Les avertissements ATS informent, ils ne bloquent jamais un choix
 * esthétique — c'est une règle produit, pas un oubli d'implémentation.
 */
export function DesignPanel({ onClose }: { onClose: () => void }) {
  const { cv, applyStyle, updateCore } = useCvEditor();
  const { showToast } = useToast();

  const [catalog, setCatalog] = useState<StyleCatalog | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [contrast, setContrast] = useState<ContrastCheck | null>(null);

  const timerRef = useRef<number | null>(null);
  const pendingRef = useRef<StyleUpdate | null>(null);

  useEffect(() => {
    let cancelled = false;
    cvImproveService
      .styleCatalog(cv!.id)
      .then((result) => {
        if (!cancelled) setCatalog(result);
      })
      .catch((error) => {
        if (!cancelled) {
          setLoadError(
            error instanceof ApiError ? error.message : "Impossible de charger les réglages de mise en forme."
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [cv?.id]);

  const flush = useCallback(async () => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    const update = pendingRef.current;
    pendingRef.current = null;
    if (!update) return;

    setIsSaving(true);
    try {
      await applyStyle(update);
    } catch (error) {
      showToast(
        error instanceof ApiError ? error.message : "La mise en forme n'a pas pu être enregistrée.",
        "error"
      );
    } finally {
      setIsSaving(false);
    }
  }, [applyStyle, showToast]);

  // Une sortie du panneau ne doit jamais perdre le dernier réglage encore
  // dans la fenêtre de regroupement.
  useEffect(() => {
    return () => {
      if (pendingRef.current) flush();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function schedule(update: StyleUpdate) {
    // Ordering uses the editor's immediate state and serialized autosave.
    // Waiting three seconds here made repeated clicks start from stale order.
    if (update.sections_order) {
      updateCore({ sections_order: update.sections_order });
      const { sections_order, ...rest } = update;
      if (Object.keys(rest).length === 0) return;
      update = rest;
    }
    const merged: StyleUpdate = {
      ...pendingRef.current,
      ...update,
      design_settings: { ...pendingRef.current?.design_settings, ...update.design_settings },
    };
    if (!merged.design_settings || Object.keys(merged.design_settings).length === 0) {
      delete merged.design_settings;
    }
    pendingRef.current = merged;

    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => flush(), GROUPING_DELAY_MS);
  }

  function patchDesign(patch: Partial<DesignSettings>) {
    schedule({ design_settings: patch });
  }

  async function checkContrast(color: string) {
    try {
      setContrast(await cvImproveService.checkContrast(cv!.id, color));
    } catch {
      setContrast(null);
    }
  }

  if (loadError) {
    return (
      <div className={styles.root}>
        <p>{loadError}</p>
        <Button type="button" variant="secondary" onClick={onClose}>
          Fermer
        </Button>
      </div>
    );
  }

  if (!catalog || !cv) {
    return (
      <div className={styles.root}>
        <Spinner size={22} />
      </div>
    );
  }

  const design = cv.design_settings;
  const order = cv.sections_order;

  function moveSection(index: number, delta: number) {
    const next = [...order];
    const target = index + delta;
    if (target < 0 || target >= next.length) return;
    [next[index], next[target]] = [next[target], next[index]];
    schedule({ sections_order: next });
  }

  return (
    <div className={styles.root}>
      {/* --- Palette --- */}
      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Palette de couleurs</h3>
        <div className={styles.paletteGrid}>
          {catalog.palettes.map((palette) => (
            <button
              key={palette.key}
              type="button"
              className={[styles.paletteCard, design.palette_key === palette.key ? styles.selected : ""]
                .filter(Boolean)
                .join(" ")}
              onClick={() =>
                patchDesign({
                  palette_key: palette.key,
                  primary_color: palette.primary,
                  accent_color: palette.accent,
                  text_color: palette.text,
                })
              }
            >
              <span className={styles.swatches}>
                {[palette.primary, palette.accent, palette.text].map((color) => (
                  <span key={color} className={styles.swatch} style={{ background: color }} />
                ))}
              </span>
              <span className={styles.cardName}>{palette.label}</span>
              <span className={styles.cardMeta}>
                <span className={styles.cardRegister}>{palette.register}</span>
                <AtsBadge level={palette.ats} />
              </span>
            </button>
          ))}
        </div>

        <div className={styles.customColor}>
          <label htmlFor="design-custom-color">Couleur personnalisée</label>
          <input
            id="design-custom-color"
            type="color"
            value={design.primary_color ?? "#1E3A5F"}
            onChange={(event) => {
              patchDesign({ primary_color: event.target.value, palette_key: null });
              checkContrast(event.target.value);
            }}
          />
          {contrast && !contrast.passes ? (
            <span className={styles.contrastWarning}>
              Contraste {contrast.ratio}:1 — sous le minimum lisible (4,5:1).
              {contrast.suggestion ? (
                <button
                  type="button"
                  className={styles.fixButton}
                  onClick={() => {
                    patchDesign({ primary_color: contrast.suggestion! });
                    checkContrast(contrast.suggestion!);
                  }}
                >
                  Utiliser {contrast.suggestion}
                </button>
              ) : null}
            </span>
          ) : contrast ? (
            <span className={styles.contrastOk}>Contraste {contrast.ratio}:1 — lisible.</span>
          ) : null}
        </div>
      </section>

      {/* --- Police --- */}
      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Police</h3>
        <div className={styles.fontGrid}>
          {catalog.font_pairs.map((pair) => (
            <button
              key={pair.key}
              type="button"
              className={[styles.fontCard, design.font_pair_key === pair.key ? styles.selected : ""]
                .filter(Boolean)
                .join(" ")}
              onClick={() =>
                patchDesign({ font_pair_key: pair.key, heading_font: pair.heading, font: pair.body })
              }
            >
              {/* Le nom de la police est écrit dans la police elle-même. */}
              <span className={styles.fontSample} style={{ fontFamily: `${pair.heading}, serif` }}>
                {pair.label}
              </span>
              <span className={styles.cardMeta}>
                <span className={styles.cardRegister}>{pair.register}</span>
                <AtsBadge level={pair.ats} />
              </span>
            </button>
          ))}
        </div>
      </section>

      {/* --- Mise en page --- */}
      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Mise en page</h3>
        <div className={styles.layoutGrid}>
          {catalog.layouts.map((layout) => (
            <button
              key={layout.key}
              type="button"
              className={[styles.layoutCard, design.layout === layout.key ? styles.selected : ""]
                .filter(Boolean)
                .join(" ")}
              onClick={() => patchDesign({ layout: layout.key as DesignSettings["layout"] })}
            >
              <LayoutThumb layout={layout.key} />
              <span className={styles.cardName}>{layout.label}</span>
              <span className={styles.cardMeta}>
                <span className={styles.cardRegister}>{layout.description}</span>
                <AtsBadge level={layout.ats} />
              </span>
            </button>
          ))}
        </div>
        {design.layout === "two_column" || design.layout === "sidebar" ? (
          <p className={styles.layoutWarning} role="note">
            <span aria-hidden="true">⚠</span>
            {catalog.layout_ats_warning}
          </p>
        ) : null}
      </section>

      {/* --- Densité --- */}
      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Densité et longueur</h3>
        <div className={styles.controls}>
          {catalog.density_controls.map((control) => {
            const current = (design as unknown as Record<string, unknown>)[control.key];
            if (control.control === "segmented" && control.options) {
              return (
                <SegmentedControl
                  key={control.key}
                  name={control.key}
                  label={control.label}
                  options={control.options}
                  value={(current as string) ?? String(control.default)}
                  onChange={(value) => patchDesign({ [control.key]: value } as Partial<DesignSettings>)}
                />
              );
            }
            const value = (current as number) ?? (control.default as number);
            return (
              <div key={control.key} className={styles.slider}>
                <label className={styles.sliderLabel} htmlFor={`design-${control.key}`}>
                  {control.label}
                  <span className={styles.sliderValue}>
                    {value}
                    {control.unit ? ` ${control.unit}` : ""}
                  </span>
                </label>
                <input
                  id={`design-${control.key}`}
                  type="range"
                  min={control.min}
                  max={control.max}
                  step={control.step}
                  value={value}
                  onChange={(event) =>
                    patchDesign({ [control.key]: Number(event.target.value) } as Partial<DesignSettings>)
                  }
                />
              </div>
            );
          })}
        </div>
      </section>

      {/* --- Éléments visuels --- */}
      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Éléments visuels</h3>
        <div className={styles.toggles}>
          {catalog.visual_toggles.map((toggle) => {
            const checked = Boolean((design as unknown as Record<string, unknown>)[toggle.key]);
            return (
              <label key={toggle.key} className={styles.toggle} htmlFor={`design-${toggle.key}`}>
                <input
                  id={`design-${toggle.key}`}
                  type="checkbox"
                  checked={checked}
                  onChange={(event) =>
                    patchDesign({ [toggle.key]: event.target.checked } as Partial<DesignSettings>)
                  }
                />
                <span className={styles.toggleText}>
                  {toggle.label}
                  {checked && toggle.caution ? (
                    <span className={styles.toggleCaution}>{toggle.caution}</span>
                  ) : null}
                </span>
              </label>
            );
          })}
        </div>
      </section>

      {/* --- Ordre des sections --- */}
      <section className={styles.block}>
        <h3 className={styles.blockTitle}>Ordre des sections</h3>
        <div className={styles.presets}>
          {catalog.section_order_presets.map((preset) => (
            <button
              key={preset.key}
              type="button"
              className={styles.preset}
              onClick={() => schedule({ sections_order: preset.order })}
              title={preset.hint}
            >
              {preset.label}
            </button>
          ))}
        </div>
        <ul className={styles.orderList}>
          {order.map((key, index) => (
            <li key={key} className={styles.orderItem}>
              <span className={styles.orderName}>{catalog.section_labels[key] ?? key}</span>
              <button
                type="button"
                className={styles.orderMove}
                onClick={() => moveSection(index, -1)}
                disabled={index === 0}
                aria-label={`Monter ${catalog.section_labels[key] ?? key}`}
              >
                ↑
              </button>
              <button
                type="button"
                className={styles.orderMove}
                onClick={() => moveSection(index, 1)}
                disabled={index === order.length - 1}
                aria-label={`Descendre ${catalog.section_labels[key] ?? key}`}
              >
                ↓
              </button>
            </li>
          ))}
        </ul>
      </section>

      <div className={styles.footer}>
        {isSaving ? (
          <span className={styles.savingHint}>
            <Spinner size={13} /> Enregistrement…
          </span>
        ) : (
          <span className={styles.savingHint}>
            Chaque réglage s&rsquo;applique aussitôt et reste annulable.
          </span>
        )}
        <div className={styles.spacer} />
        <Button type="button" variant="secondary" onClick={() => flush().then(onClose)}>
          Terminé
        </Button>
      </div>
    </div>
  );
}

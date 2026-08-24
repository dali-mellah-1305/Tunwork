"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { useCvEditor } from "@/hooks/useCvEditor";
import { CvDocument } from "./CvDocument";
import styles from "./PreviewPane.module.css";

const A4_HEIGHT_MM = 297;
const PX_PER_MM = 96 / 25.4;
const PAGE_HEIGHT_PX = A4_HEIGHT_MM * PX_PER_MM;

const ZOOM_MIN = 0.5;
const ZOOM_MAX = 1.3;
const ZOOM_STEP = 0.1;

export function PreviewPane() {
  const { cv } = useCvEditor();
  const [zoom, setZoom] = useState(0.75);
  const [pageCount, setPageCount] = useState(1);
  const documentRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = documentRef.current;
    if (!node) return;

    const observer = new ResizeObserver((entries) => {
      const height = entries[0]?.contentRect.height ?? node.offsetHeight;
      setPageCount(Math.max(1, Math.ceil(height / PAGE_HEIGHT_PX)));
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, [cv?.id]);

  if (!cv) return null;

  return (
    <div className={styles.pane}>
      <div className={styles.toolbar}>
        <div className={styles.zoomControls}>
          <button
            type="button"
            className={styles.zoomButton}
            onClick={() => setZoom((z) => Math.max(ZOOM_MIN, +(z - ZOOM_STEP).toFixed(2)))}
            aria-label="Réduire l'aperçu"
          >
            −
          </button>
          <span className={styles.zoomLabel}>{Math.round(zoom * 100)}%</span>
          <button
            type="button"
            className={styles.zoomButton}
            onClick={() => setZoom((z) => Math.min(ZOOM_MAX, +(z + ZOOM_STEP).toFixed(2)))}
            aria-label="Agrandir l'aperçu"
          >
            +
          </button>
        </div>
        <span className={styles.pageCount}>
          {pageCount} page{pageCount > 1 ? "s" : ""}
        </span>
        <Button type="button" variant="secondary" small onClick={() => window.print()}>
          Imprimer / Export PDF
        </Button>
      </div>

      <div className={styles.viewport}>
        <div className={styles.zoomWrapper} style={{ transform: `scale(${zoom})` }}>
          <CvDocument ref={documentRef} cv={cv} />
        </div>
      </div>
    </div>
  );
}

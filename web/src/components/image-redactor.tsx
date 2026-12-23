"use client";

import { useEffect, useRef, useState } from "react";

export function ImageRedactor({
  file,
  onApply,
  onCancel,
}: {
  file: File;
  onApply: (file: File) => void;
  onCancel: () => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const [ready, setReady] = useState(false);
  const [count, setCount] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    createImageBitmap(file)
      .then((bitmap) => {
        if (!active || !canvas.current) {
          bitmap.close();
          return;
        }
        const scale = Math.min(1, 2000 / Math.max(bitmap.width, bitmap.height));
        canvas.current.width = Math.round(bitmap.width * scale);
        canvas.current.height = Math.round(bitmap.height * scale);
        canvas.current
          .getContext("2d")
          ?.drawImage(
            bitmap,
            0,
            0,
            canvas.current.width,
            canvas.current.height,
          );
        bitmap.close();
        setReady(true);
      })
      .catch(() => setError("图片无法打开，请换一张图片。"));
    return () => {
      active = false;
    };
  }, [file]);
  function point(event: React.PointerEvent<HTMLCanvasElement>) {
    const c = event.currentTarget,
      box = c.getBoundingClientRect();
    return {
      x: Math.max(
        0,
        Math.min(c.width, ((event.clientX - box.left) * c.width) / box.width),
      ),
      y: Math.max(
        0,
        Math.min(c.height, ((event.clientY - box.top) * c.height) / box.height),
      ),
    };
  }
  function save() {
    canvas.current?.toBlob((blob) => {
      if (!blob) {
        setError("无法生成处理图片。");
        return;
      }
      if (blob.size > 8 * 1024 * 1024) {
        setError("处理后图片超过 8 MB，请使用较小的图片。");
        return;
      }
      onApply(new File([blob], "redacted-image.png", { type: "image/png" }));
    }, "image/png");
  }
  return (
    <section
      aria-label="图片遮挡编辑"
      className="my-3 rounded-lg border border-[var(--line-strong)] p-3"
    >
      <p className="text-sm">
        在图片上拖动矩形，覆盖姓名、证件号等区域。保存后只使用处理后的图片，识别前请检查是否遮挡完整。
      </p>
      <canvas
        ref={canvas}
        onPointerCancel={() => {
          start.current = null;
        }}
        aria-label="拖动以遮挡图片区域"
        className="my-2 max-h-96 max-w-full touch-none border border-[var(--line)]"
        onPointerDown={(event) => {
          if (!ready) return;
          start.current = point(event);
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerUp={(event) => {
          const from = start.current;
          if (!from) return;
          const to = point(event);
          const ctx = event.currentTarget.getContext("2d");
          if (ctx) {
            ctx.fillStyle = "#000000";
            ctx.fillRect(
              Math.min(from.x, to.x),
              Math.min(from.y, to.y),
              Math.max(2, Math.abs(to.x - from.x)),
              Math.max(2, Math.abs(to.y - from.y)),
            );
            setCount((c) => c + 1);
          }
          start.current = null;
        }}
      />
      <p className="text-xs">
        已遮挡 {count} 处。图片可能缩小到最长边 2000
        像素，可能影响识别清晰度。键盘用户可用“遮挡整张”或取消后使用已处理图片。
      </p>
      <div className="mt-2 flex flex-wrap gap-2">
        <button
          type="button"
          disabled={!ready}
          onClick={() => {
            const c = canvas.current,
              ctx = c?.getContext("2d");
            if (c && ctx) {
              ctx.fillStyle = "#000";
              ctx.fillRect(0, 0, c.width, c.height);
              setCount((v) => v + 1);
            }
          }}
          className="rounded-lg border px-3"
        >
          遮挡整张
        </button>
        <button
          type="button"
          disabled={!ready || !count}
          onClick={save}
          className="rounded-lg bg-[var(--primary)] px-3 text-white"
        >
          保存遮挡并预览
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border px-3"
        >
          取消遮挡
        </button>
      </div>
      <p role="alert">{error}</p>
    </section>
  );
}

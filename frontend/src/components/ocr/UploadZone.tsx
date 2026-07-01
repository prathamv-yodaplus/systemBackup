import React, { useRef } from 'react';

interface UploadZoneProps {
  file: File | null;
  onFile: (f: File) => void;
  disabled?: boolean;
}

const UploadZone: React.FC<UploadZoneProps> = ({ file, onFile, disabled = false }) => {
  const ref = useRef<HTMLInputElement>(null);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (disabled) return;
    const dropped = e.dataTransfer.files[0];
    if (dropped) onFile(dropped);
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    if (picked) onFile(picked);
  };

  return (
    <div
      onDrop={handleDrop}
      onDragOver={(e) => e.preventDefault()}
      onClick={() => !disabled && ref.current?.click()}
      className={`flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed p-8 transition-all
        ${file
          ? 'border-brand-green bg-brand-green-light cursor-default'
          : 'border-brand-border bg-gray-50 hover:border-brand-green hover:bg-brand-green-light cursor-pointer'
        }
        ${disabled ? 'opacity-60 cursor-not-allowed' : ''}`}
    >
      <input
        ref={ref}
        type="file"
        accept="image/*,.pdf"
        className="hidden"
        onChange={handleChange}
        disabled={disabled}
      />

      {file ? (
        <>
          <div className="w-10 h-10 rounded-full bg-brand-green flex items-center justify-center text-white text-lg">✓</div>
          <p className="text-sm font-semibold text-brand-green-dark">{file.name}</p>
          <p className="text-xs text-brand-muted">{(file.size / 1024).toFixed(1)} KB · ready to upload</p>
          {!disabled && (
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); ref.current?.click(); }}
              className="text-xs text-brand-muted underline mt-1"
            >
              Change file
            </button>
          )}
        </>
      ) : (
        <>
          <div className="text-3xl text-brand-muted">📄</div>
          <p className="text-sm font-semibold text-brand-text">Click or drag & drop</p>
          <p className="text-xs text-brand-muted">JPG, PNG, PDF · Max 10 MB</p>
        </>
      )}
    </div>
  );
};

export default UploadZone;

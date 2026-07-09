import React from 'react';
import { BASE } from '../../service/requestsApi';

interface ImageGalleryProps {
  paths: string[];
}

// paths come back from the backend as /files/{request_id}/{pipeline}/... — relative
// to the backend origin, not the frontend's, so every <img> needs the BASE prefix.
const ImageGallery: React.FC<ImageGalleryProps> = ({ paths }) => {
  if (paths.length === 0) {
    return <span className="text-brand-muted italic text-xs">No step images saved</span>;
  }

  return (
    <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
      {paths.map((path) => {
        const url = `${BASE}${path}`;
        const label = path.split('/').slice(-2).join('/');
        return (
          <a
            key={path}
            href={url}
            target="_blank"
            rel="noreferrer"
            className="group block rounded-lg border border-brand-border overflow-hidden hover:border-brand-green transition-colors"
            title={label}
          >
            <img
              src={url}
              alt={label}
              loading="lazy"
              className="w-full h-20 object-cover bg-gray-50"
            />
            <span className="block truncate px-1.5 py-1 text-[10px] text-brand-muted group-hover:text-brand-green">
              {label}
            </span>
          </a>
        );
      })}
    </div>
  );
};

export default ImageGallery;

import React from "react";
import "./Recommend.css";

function Recommend({ sneaker, backendUrl }) {
  function formatReleaseDate(dateString) {
    if (!dateString) return "N/A";
    const date = new Date(dateString);
    return date.toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
    });
  }

  const handleCardClick = () => {
    if (sneaker.url) {
      window.open(sneaker.url, "_blank", "noopener,noreferrer");
    }
  };

  return (
    <div className="rec-card" onClick={handleCardClick} style={{ cursor: "pointer" }}>
      <strong>{sneaker.name}</strong>
      <div className="rec-image-wrapper">
        <img
          src={`${backendUrl}/images/${sneaker.image}`}
          alt={sneaker.name}
          className="rec-image"
        />
      </div>
      <p>Similarity: {(sneaker.score * 100).toFixed(1)}%</p>
      <div className="rec-bottom-strip">
        <span>~${sneaker.price}</span>
        <span>{formatReleaseDate(sneaker.release)}</span>
      </div>
    </div>
  );
}

export default Recommend;

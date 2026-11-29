import { useState } from "react";
import { formatINR, type PriceHistoryPoint } from "../data/products";

interface PriceHistoryChartProps {
  history: PriceHistoryPoint[];
}

export default function PriceHistoryChart({ history }: PriceHistoryChartProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  if (!history || history.length < 2) {
    return null;
  }

  // Extract prices (prefer total with shipping, otherwise base price)
  const prices = history.map((h) => h.total ?? h.price);
  const minPrice = Math.min(...prices);
  const maxPrice = Math.max(...prices);
  const priceRange = maxPrice - minPrice || 1; // prevent divide-by-zero if all prices are identical

  // SVG dimensions & margins
  const width = 640;
  const height = 180;
  const paddingX = 45;
  const paddingTop = 25;
  const paddingBottom = 35;
  const chartHeight = height - paddingTop - paddingBottom;
  const chartWidth = width - paddingX * 2;

  // Calculate coordinates for each point
  const points = history.map((item, idx) => {
    const val = item.total ?? item.price;
    const x = paddingX + (idx / (history.length - 1)) * chartWidth;
    // Invert Y so higher price is higher on the screen
    const y = paddingTop + chartHeight - ((val - minPrice) / priceRange) * chartHeight;
    return { x, y, value: val, item };
  });

  // Construct SVG path string for the line
  const pathD = points.reduce((acc, pt, i) => {
    return i === 0 ? `M ${pt.x} ${pt.y}` : `${acc} L ${pt.x} ${pt.y}`;
  }, "");

  // Construct closed area path for the soft gradient below the line
  const areaD = `${pathD} L ${points[points.length - 1].x} ${height - paddingBottom} L ${points[0].x} ${height - paddingBottom} Z`;

  return (
    <div className="mt-6 rounded-2xl bg-slate-50/70 p-5 border border-slate-100">
      <div className="flex items-center justify-between text-xs font-semibold text-slate-500 mb-2">
        <span>30-Day Trend Curve</span>
        {hoveredIndex !== null ? (
          <span className="text-blue-600 bg-blue-50 px-2.5 py-1 rounded-md border border-blue-100 font-bold">
            {points[hoveredIndex].item.marketplace}: {formatINR(points[hoveredIndex].value)}
          </span>
        ) : (
          <span className="text-slate-400 font-normal">Hover points to inspect prices</span>
        )}
      </div>

      <div className="relative w-full overflow-hidden">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto overflow-visible select-none"
        >
          <defs>
            {/* Soft gradient fill under chart */}
            <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#2563eb" stopOpacity="0.25" />
              <stop offset="100%" stopColor="#2563eb" stopOpacity="0.0" />
            </linearGradient>
          </defs>

          {/* Horizontal grid guide lines */}
          <line
            x1={paddingX}
            y1={paddingTop}
            x2={width - paddingX}
            y2={paddingTop}
            stroke="#e2e8f0"
            strokeDasharray="4 4"
            strokeWidth="1"
          />
          <text
            x={paddingX - 8}
            y={paddingTop + 4}
            textAnchor="end"
            fontSize="10"
            fill="#94a3b8"
            fontWeight="bold"
          >
            {formatINR(maxPrice)}
          </text>

          <line
            x1={paddingX}
            y1={height - paddingBottom}
            x2={width - paddingX}
            y2={height - paddingBottom}
            stroke="#e2e8f0"
            strokeDasharray="4 4"
            strokeWidth="1"
          />
          <text
            x={paddingX - 8}
            y={height - paddingBottom + 4}
            textAnchor="end"
            fontSize="10"
            fill="#94a3b8"
            fontWeight="bold"
          >
            {formatINR(minPrice)}
          </text>

          {/* Area fill under curve */}
          <path d={areaD} fill="url(#priceGradient)" />

          {/* Main trend line */}
          <path
            d={pathD}
            fill="none"
            stroke="#2563eb"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* Data point circles */}
          {points.map((pt, idx) => {
            const isHovered = hoveredIndex === idx;
            return (
              <g
                key={idx}
                onMouseEnter={() => setHoveredIndex(idx)}
                onMouseLeave={() => setHoveredIndex(null)}
                className="cursor-pointer"
              >
                {/* Invisible larger hover target circle */}
                <circle cx={pt.x} cy={pt.y} r="16" fill="transparent" />

                {/* Visible outer halo on hover */}
                {isHovered && (
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r="8"
                    fill="#93c5fd"
                    opacity="0.6"
                    className="animate-ping"
                  />
                )}

                {/* Main point */}
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={isHovered ? "6" : "4.5"}
                  fill="#ffffff"
                  stroke="#2563eb"
                  strokeWidth={isHovered ? "3" : "2.5"}
                  className="transition-all duration-150"
                />

                {/* Bottom Date/Marketplace Label */}
                <text
                  x={pt.x}
                  y={height - 12}
                  textAnchor="middle"
                  fontSize="10"
                  fill={isHovered ? "#1e293b" : "#64748b"}
                  fontWeight={isHovered ? "bold" : "normal"}
                >
                  {pt.item.marketplace}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}

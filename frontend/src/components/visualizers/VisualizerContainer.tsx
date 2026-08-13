import { useEffect, useRef } from "react";
import * as d3 from "d3";

interface VisualizerContainerProps {
  phase: string;
  data: Record<string, unknown> | null;
}

export default function VisualizerContainer({ phase, data }: VisualizerContainerProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current) return;
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    svg
      .append("text")
      .attr("x", svgRef.current.clientWidth / 2)
      .attr("y", svgRef.current.clientHeight / 2)
      .attr("text-anchor", "middle")
      .attr("fill", "currentColor")
      .attr("font-size", 14)
      .text(`可视化面板: ${phase}${data ? " (数据已加载)" : ""}`);
  }, [phase, data]);

  return (
    <svg
      ref={svgRef}
      className="visualizer-svg"
      width="100%"
      height="100%"
      style={{ minHeight: 300 }}
    />
  );
}

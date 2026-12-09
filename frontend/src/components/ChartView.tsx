import { lazy, Suspense, useState } from "react";
import type { PlotlyChartData } from "../lib/data/derive";

const PlotlyChart = lazy(async () => {
  const [{ default: plotly }, { default: createPlotlyComponent }] = await Promise.all([
    import("plotly.js-dist-min"),
    import("react-plotly.js/factory"),
  ]);
  return { default: createPlotlyComponent(plotly) };
});

export default function ChartView({ chartData }: { chartData: PlotlyChartData }) {
  const [chartError, setChartError] = useState<string | null>(null);

  function handlePlotError(error: Readonly<Error>) {
    setChartError(error.message);
  }

  return (
    <figure className="chart-view" aria-labelledby="chart-caption">
      <figcaption id="chart-caption" className="view-heading">
        <div>
          <h3>{chartData.title}</h3>
          <p>Interactive ARGO observation chart</p>
        </div>
      </figcaption>
      {chartError ? (
        <div className="view-empty" role="alert">
          <strong>Chart couldn’t be displayed.</strong>
          <details><summary>Technical details</summary><pre>{chartError}</pre></details>
        </div>
      ) : (
        <Suspense fallback={<div className="view-loading" role="status">Loading chart…</div>}>
          <PlotlyChart
            data={chartData.data}
            layout={{ ...chartData.layout, autosize: true }}
            config={{ responsive: true, displaylogo: false }}
            useResizeHandler
            className="plotly-chart"
            style={{ width: "100%", height: "410px" }}
            onError={handlePlotError}
          />
        </Suspense>
      )}
    </figure>
  );
}

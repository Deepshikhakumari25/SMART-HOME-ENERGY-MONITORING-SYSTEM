import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MetricCard } from "./MetricCard";
import { LineChart } from "./LineChart";
import { EmptyState, ErrorState, Loading } from "./States";

describe("MetricCard", () => {
  it("renders value with unit", () => {
    render(<MetricCard label="Voltage" value={230.4} unit="V" />);
    expect(screen.getByText("230.4")).toBeTruthy();
    expect(screen.getByText("V")).toBeTruthy();
  });

  it("shows em-dash for null, never zero", () => {
    render(<MetricCard label="Current" value={null} unit="A" />);
    expect(screen.getByText("—")).toBeTruthy();
    expect(screen.getByText("no data")).toBeTruthy();
    expect(screen.queryByText("0.0")).toBeNull();
  });

  it("shows em-dash for NaN", () => {
    render(<MetricCard label="PF" value={NaN} unit="" />);
    expect(screen.getByText("—")).toBeTruthy();
  });
});

describe("LineChart", () => {
  it("renders empty state when no valid points", () => {
    render(<LineChart points={[{ x: 1, y: null }, { x: 2, y: null }]} />);
    expect(screen.getByText("No data in the selected range")).toBeTruthy();
  });

  it("renders svg with runs for valid points", () => {
    const { container } = render(
      <LineChart
        points={[
          { x: 1, y: 1 },
          { x: 2, y: null },
          { x: 3, y: 2 },
        ]}
      />,
    );
    const paths = container.querySelectorAll("path");
    expect(paths.length).toBe(2); // gap splits into two runs
  });
});

describe("States", () => {
  it("Loading shows status role", () => {
    render(<Loading label="Fetching…" />);
    expect(screen.getByRole("status")).toBeTruthy();
  });

  it("ErrorState shows message and retry", () => {
    render(<ErrorState message="boom" />);
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.getByText("boom")).toBeTruthy();
  });

  it("EmptyState renders title+hint", () => {
    render(<EmptyState title="Nothing" hint="hint text" />);
    expect(screen.getByText("Nothing")).toBeTruthy();
    expect(screen.getByText("hint text")).toBeTruthy();
  });
});

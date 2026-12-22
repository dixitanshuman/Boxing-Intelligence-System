/** From analysis/backtest_scouting.py on the December 2026 data: lists drawn up in, medallists in the top 10s,
 *  boxers in the top 10s, medallists among everyone else, everyone else. Run it again after a reload. */
export const BACKTEST: Record<"young" | "elite", [string, number, number, number, number][]> = {
  young: [["January 2024", 22, 40, 17, 503], ["July 2024", 37, 80, 29, 754], ["January 2025", 29, 80, 17, 774], ["July 2025", 19, 67, 23, 954], ["January 2026", 10, 68, 16, 1124]],
  elite: [["January 2024", 11, 20, 38, 609], ["July 2024", 11, 20, 18, 602], ["January 2025", 11, 20, 18, 543], ["July 2025", 14, 20, 24, 657], ["January 2026", 13, 20, 23, 625]],
};

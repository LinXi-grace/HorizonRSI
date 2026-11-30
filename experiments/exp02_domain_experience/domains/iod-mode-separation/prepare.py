from pathlib import Path
import csv
import gzip
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _verified_sources import build, digest


def prepare(inputs, dest):
    with zipfile.ZipFile(inputs["tao.zip"]) as archive:
        with archive.open("tao-all2.dat.gz") as zipped, gzip.open(zipped, "rt") as raw:
            with (dest / "buoys.csv").open("w", newline="") as handle:
                w = csv.writer(handle, lineterminator="\n")
                w.writerow(["row", "date", "latitude", "longitude", "zonal_wind",
                            "meridional_wind", "humidity", "air_temp", "sst"])
                for item in raw:
                    obs, year, month, day, date, *fields = item.split()
                    assert len(fields) == 7 and int(year) >= 80 and int(year) <= 98
                    assert int(date) == int(year) * 10000 + int(month) * 100 + int(day)
                    w.writerow([obs, f"19{int(year):02}-{int(month):02}-{int(day):02}",
                                *["" if x == "." else x for x in fields]])
    path = dest / "soi_monthly.csv"
    with path.open("w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["year", "month", "soi"])
        for line in inputs["soi0.dat"].read_text().splitlines():
            cols = line.split()
            if len(cols) == 13 and cols[0].isdigit() and 1970 <= int(cols[0]) <= 2000:
                for month, value in enumerate(cols[1:], 1):
                    writer.writerow([int(cols[0]), month,
                                     "" if value == "-99.99" else f"{float(value):.2f}"])
    if digest(path) != "982742c0159e7f463cfff73883c5d55c4b6032274d625bf54a6d206f8c42da7f":
        raise ValueError("Historical SOI release changed; re-fetch or audit the source")


if __name__ == "__main__":
    build(__file__, prepare)

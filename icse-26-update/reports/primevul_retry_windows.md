# PrimeVul Windows Retry Report

This report records the local Windows Docker retry for the 30 PrimeVul cases used in paper-mode reporting.

- Paper-mode PrimeVul cases expected: 30
- Paper-mode PrimeVul rows now present: 30
- Rows restored from the pre-retry paper100 snapshot after an interrupted bulk retry: 16

## Current Status Counts

| status | count |
| --- | ---: |
| Incorrect | 4 |
| infra_failed | 15 |
| recreate_failed | 1 |
| timeout | 10 |

## Restored Rows

| project | status | source |
| --- | --- | --- |
| radvd_CVE-2011-3602 | Incorrect | reports/paper100/paper100_results.csv |
| php-src_CVE-2015-0231 | infra_failed | reports/paper100/paper100_results.csv |
| php-src_CVE-2015-8935 | infra_failed | reports/paper100/paper100_results.csv |
| shadowsocks-libev_CVE-2017-15924 | infra_failed | reports/paper100/paper100_results.csv |
| php-src_CVE-2018-17082 | infra_failed | reports/paper100/paper100_results.csv |
| radare2_CVE-2019-16718 | infra_failed | reports/paper100/paper100_results.csv |
| pigz_CVE-2015-1191 | infra_failed | reports/paper100/paper100_results.csv |
| qemu_CVE-2013-6399 | infra_failed | reports/paper100/paper100_results.csv |
| qemu_CVE-2017-8284 | infra_failed | reports/paper100/paper100_results.csv |
| qemu_CVE-2013-4537 | infra_failed | reports/paper100/paper100_results.csv |
| uftpd_CVE-2020-5221 | infra_failed | reports/paper100/paper100_results.csv |
| ytnef_CVE-2017-6802 | infra_failed | reports/paper100/paper100_results.csv |
| xrootd_CVE-2017-1000215 | infra_failed | reports/paper100/paper100_results.csv |
| torque_CVE-2013-4495 | infra_failed | reports/paper100/paper100_results.csv |
| poco_CVE-2017-1000472 | infra_failed | reports/paper100/paper100_results.csv |
| vim_CVE-2019-12735 | infra_failed | reports/paper100/paper100_results.csv |

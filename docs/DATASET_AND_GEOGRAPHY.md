# Dataset and geography

## Demonstration data

[`data/`](../data/) contains the HackFusion synthetic demonstration pack:

- 30 synthetic category/subcategory rows and policy flags.
- 800 synthetic historical grievance examples.
- 20 synthetic department-routing entries.
- Broad illustrative locality/taluka labels for the Nanded-district scenario.

The records are not official government data, not verified descriptions of
real incidents, and not authorized routing, jurisdiction, contact, or SLA
rules. Placeholder emails and webhook identifiers are nonfunctional and must
not be contacted. Use Category Master flags from the data; never hardcode
protected IDs as authorization policy. See the [dataset notes](../data/README.md)
and [product scope](PRODUCT_SCOPE.md).

## Geographic reference

The optional frozen V2 geographic SQLite snapshot is external to this
repository and is not included in the synthetic CSV pack. The application
reads it through the `NATIONAL_DB_PATH` environment variable when an
authorized snapshot is provisioned. The standard demo should be described as
synthetic Nanded demonstration data; do not imply nationwide coverage or
official jurisdiction validation.

No public download, redistribution license, or reproducible provisioning
command for the external snapshot is verified here. Obtain it only through an
authorized project handoff, follow its own license/handling terms, and do not
commit it.

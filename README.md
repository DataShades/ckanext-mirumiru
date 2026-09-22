[![Tests](https://github.com/DataShades/ckanext-mirumiru/workflows/Tests/badge.svg?branch=main)](https://github.com/DataShades/ckanext-mirumiru/actions)

# ckanext-mirumiru

Preview text-based resources (code, config, markup) with syntax highlighting, powered by
[Prism.js](https://prismjs.com/). Adds a "Mirumiru Viewer" resource view that renders the resource's
content as highlighted, read-only source code, instead of forcing a download.

Supported resource formats are listed in `ckanext.mirumiru.const.SUPPORTED_FORMATS` and currently
include (X)HTML, XML, CSS, JS/TS, JSON(-LD), YAML, INI, Dockerfile, SQL, R, reST, Markdown, Rust,
PHP, Python, Ruby, Bash, C/C++, Go, TOML, Properties, GraphQL, RDF/XML, Turtle, CSV and plain text.

Plain text (`txt`) is displayed as-is without syntax highlighting - Prism has no "plaintext"
grammar of its own. RDF (`rdf`) is treated as RDF/XML and highlighted using the XML grammar; for
Turtle-serialized RDF, use the `ttl` format instead.

Cross-domain resources are streamed through a small server-side proxy so the browser doesn't have to
make a cross-origin request directly; the proxy resolves the resource by id through CKAN's normal
`resource_show`/`resource_view_show` actions, so the same read-permission checks that apply to the
resource elsewhere in CKAN (private datasets, draft state, etc.) apply to the preview too.


## Requirements

Compatibility with core CKAN versions:

| CKAN version | Compatible? |
| ------------ | ----------- |
| 2.12         | yes         |
| 2.13         | not tested  |

Suggested values:

* "yes"
* "not tested" - I can't think of a reason why it wouldn't work
* "not yet" - there is an intention to get it working
* "no"


## Installation

To install ckanext-mirumiru:

1. Activate your CKAN virtual environment, for example:

     . /usr/lib/ckan/default/bin/activate

2. Clone the source and install it on the virtualenv

    git clone https://github.com/DataShades/ckanext-mirumiru.git
    cd ckanext-mirumiru
    pip install -e .

3. Add `mirumiru_view` to the `ckan.plugins` setting in your CKAN
   config file (by default the config file is located at
   `/etc/ckan/default/ckan.ini`).

4. Restart CKAN. For example if you've deployed CKAN with Apache on Ubuntu:

     sudo service apache2 reload


## Config settings

Mirumiru has no config settings of its own, but the server-side proxy it uses for cross-domain
resources shares CKAN core's resource-proxy settings:

	# Request timeout, in seconds, for the mirumiru proxy (optional, default: 5).
	ckan.resource_proxy.timeout = 5

	# Maximum number of bytes the mirumiru proxy will stream back (optional, default: 10MB).
	ckan.resource_proxy.max_file_size = 10485760

	# Chunk size, in bytes, used when streaming through the mirumiru proxy (optional, default: 128KB).
	ckan.resource_proxy.chunk_size = 131072

	# Outbound proxy the mirumiru proxy uses when fetching remote resources (optional).
	ckan.download_proxy = http://my-proxy:8080


## Developer installation

To install ckanext-mirumiru for development, activate your CKAN virtualenv and
do:

    git clone https://github.com/DataShades/ckanext-mirumiru.git
    cd ckanext-mirumiru
    pip install -e .[dev]


## Tests

To run the tests, do:

    pytest --ckan-ini=test.ini


## Releasing a new version of ckanext-mirumiru

If ckanext-mirumiru should be available on PyPI you can follow these steps to publish a new version:

1. Update the version number in the `pyproject.toml` file. See [PEP 440](http://legacy.python.org/dev/peps/pep-0440/#public-version-identifiers) for how to choose version numbers.

2. Make sure you have the latest version of necessary packages:

    pip install --upgrade setuptools wheel twine

3. Create a source and binary distributions of the new version:

       python -m build && twine check dist/*

   Fix any errors you get.

4. Upload the source distribution to PyPI:

       twine upload dist/*

5. Commit any outstanding changes:

       git commit -a
       git push

6. Tag the new release of the project on GitHub with the version number from
   the `pyproject.toml` file. For example if the version number in `pyproject.toml` is
   0.0.1 then do:

       git tag 0.0.1
       git push --tags

## License

[AGPL](https://www.gnu.org/licenses/agpl-3.0.en.html)

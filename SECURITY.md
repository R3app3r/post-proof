# Security

post-proof reads files on your machine and writes one output folder. This is what it touches.

## What it reads

- The data file, and the pictures, videos and documents it names. A path that leaves the folder of the data file is refused unless you allow that folder with `--allow`.
- Nothing else: no environment variables, no accounts, no keys.

## What it writes

- The output folder. A folder that holds files post-proof did not make is refused, and a rebuild deletes only the files listed in `.post-proof.json` there.
- `init` and `import` write a new `posts.json` and refuse to replace one (`import --force` does). `links` updates `link_cards` in the data file and saves preview pictures in `link-cards/`.

## What leaves the machine

Nothing, except with `links`: it requests the pages named in your posts and their share pictures. It refuses addresses that are not on the public internet, also after a redirect, and stops at 8 MB.

## The page

- Post texts are data in the page and are escaped when shown. A content security policy allows only the page's own script, by its hash, and blocks every remote request.
- `client.html` does not contain the notes, checks or statuses, not even hidden. `index.html` does: do not send it when the notes are private.
- Pictures shown on the page are copies without metadata and without their file names. The files in `posts/` are your originals with whatever metadata they have; a GPS position is reported as a warning. Videos are copied as they are when a browser can play them.

## Reporting a problem

Please use GitHub's private reporting on this repository (Security > Report a vulnerability), not a public issue.

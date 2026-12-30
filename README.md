# Subs

A personal, single-user web app I built to track my subscriptions and recurring expenses.

Subs provides a simple dashboard for tracking active and cancelled subscriptions, monitoring monthly and yearly spending, visualizing expenses by category, and keeping track of upcoming payments through an iCalendar feed.

## Development

### Requirements

- Python 3.15+ and uv
- Node.js 26 and Bun
- PostgreSQL

### Setup

Clone the repository and install the dependencies:

```bash
git clone https://github.com/ilikejuraj/subs.git
cd subs

uv sync
bun install
```

Create your local environment file:

```bash
cp .env.example .env
```

Configure the values in `.env`, including your PostgreSQL connection URL, secret key, passphrase hash, and calendar feed token.

Run the database migrations:

```bash
uv run flask --app app db upgrade
```

Start the frontend development server:

```bash
bun run dev
```

Then start Flask in another terminal:

```bash
uv run flask run --debug
```

### Icons

Subs finds the icon of a service when you save it, and stores a copy. To look up the icons of all saved subscriptions again, run:

```bash
uv run flask --app app refresh-icons
```

For the deployed app, start the **Refresh icons** workflow on the **Actions** tab of the GitHub repository.

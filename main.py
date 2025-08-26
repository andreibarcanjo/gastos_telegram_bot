import yaml
import pandas as pd
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import os
# --- Funções de Leitura e Gravação ---


# Caminho do arquivo de dados
DATA_FILE = 'data/expenses.csv'


def load_expenses():
    try:
        # Adiciona o parse_dates para garantir o tipo correto da coluna 'date'
        df = pd.read_csv(DATA_FILE, parse_dates=['date'])
        return df
    except FileNotFoundError:
        return pd.DataFrame(columns=['date', 'person', 'amount', 'description'])


def save_expenses(df):
    df.to_csv(DATA_FILE, index=False)

# --- Carrega Configurações ---


with open('config.yaml', 'r') as file:
    config = yaml.safe_load(file)

TOKEN = os.environ.get('TELEGRAM_TOKEN')
CLOSING_DAY = config['financials']['closing_day']
# O payment_day não é usado na lógica atual, mas é bom mantê-lo
PAYMENT_DAY = config['financials']['payment_day']


# --- Comandos do Bot ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Envia uma mensagem de boas-vindas quando o comando /start é emitido."""
    await update.message.reply_text(
        'Olá! Sou seu bot de controle de gastos. Use /gasto para registrar um gasto e /relatorio para ver os totais.'
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Envia uma mensagem de ajuda."""
    await update.message.reply_text(
        'Comandos:\n'
        '/gasto <ele/ela> <valor> <descricao> - Ex: /gasto ele 50.00 cinema\n'
        '/relatorio - Mostra o total de gastos da fatura atual.'
    )


async def add_expense(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Adiciona um novo gasto."""
    try:
        args = context.args
        if len(args) < 3:
            await update.message.reply_text('Uso incorreto. Ex: /gasto ele 50.00 cinema')
            return

        person = args[0].lower()
        if person not in ['ele', 'ela']:
            await update.message.reply_text('A pessoa deve ser "ele" ou "ela".')
            return

        amount = float(args[1])
        description = ' '.join(args[2:])
        date = pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')

        expenses = load_expenses()
        new_expense = pd.DataFrame([{
            'date': date,
            'person': person,
            'amount': amount,
            'description': description
        }])

        expenses = pd.concat([expenses, new_expense], ignore_index=True)
        save_expenses(expenses)

        await update.message.reply_text(
            f'Gasto de R${amount:.2f} para {person} registrado com sucesso.'
        )
    except (ValueError, IndexError):
        await update.message.reply_text('Valor ou formato incorreto. Ex: /gasto ele 50.00 cinema')


async def generate_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Gera um relatório de gastos da fatura atual."""
    expenses = load_expenses()

    if expenses.empty:
        await update.message.reply_text('Ainda não há gastos registrados.')
        return

    # Filtra os gastos da fatura atual
    today = pd.Timestamp.now()
    closing_date = today.replace(day=CLOSING_DAY)

    if today.day > CLOSING_DAY:
        start_date = closing_date + pd.Timedelta(days=1)
    else:
        start_date = (closing_date - pd.DateOffset(months=1)) + \
            pd.Timedelta(days=1)

    end_date = today

    current_period_expenses = expenses[
        (pd.to_datetime(expenses['date']) >= start_date) &
        (pd.to_datetime(expenses['date']) <= end_date)
    ]

    if current_period_expenses.empty:
        await update.message.reply_text('Ainda não há gastos registrados para a fatura atual.')
        return

    # Calcula os totais e filtra os gastos de cada pessoa
    gastos_ele = current_period_expenses[current_period_expenses['person'] == 'ele'][[
        'description', 'amount']]
    total_ele = gastos_ele['amount'].sum()

    gastos_ela = current_period_expenses[current_period_expenses['person'] == 'ela'][[
        'description', 'amount']]
    total_ela = gastos_ela['amount'].sum()

    total_geral = total_ele + total_ela

    # Formata a string de cada gasto
    gastos_ele_str = ""
    for _, row in gastos_ele.iterrows():
        gastos_ele_str += f"- {row['description']}: R${row['amount']:.2f}\n"

    gastos_ela_str = ""
    for _, row in gastos_ela.iterrows():
        gastos_ela_str += f"- {row['description']}: R${row['amount']:.2f}\n"

    # Constrói a mensagem final do relatório
    report_message = (
        f"**Relatório de Gastos da Fatura Atual**\n\n"
        f"**Meus Gastos:** R${total_ele:.2f}\n{gastos_ele_str}\n"
        f"**Gastos da minha namorada linda perfeita:** R${total_ela:.2f}\n{gastos_ela_str}\n"
        f"**Total Geral:** R${total_geral:.2f}\n"
    )

    await update.message.reply_text(report_message, parse_mode='Markdown')

# --- Execução do Bot ---


def main() -> None:
    """Inicia o bot."""
    application = Application.builder().token(TOKEN).build()

    # Registra os handlers (manipuladores) dos comandos
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("gasto", add_expense))
    application.add_handler(CommandHandler("relatorio", generate_report))

    # Inicia o bot
    application.run_polling()


if __name__ == "__main__":
    main()

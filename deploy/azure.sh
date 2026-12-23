#!/bin/bash
# Creates and manages the public server on Azure for Students.
# Made for Azure Cloud Shell (Bash), where the Azure account is already open:
#
#   bash <(curl -fsSL ADDRESS_OF_THIS_FILE) create NAME
set -euo pipefail

REPOSITORY=https://github.com/azmy1-wq/trading-floor-simulator.git
VM=trading-floor
FOLDER=/opt/trading-floor-simulator
# Student accounts may use a few regions only. The closest and cheapest first.
PREFERRED="swedencentral italynorth francecentral germanywestcentral polandcentral austriaeast switzerlandnorth spaincentral norwayeast uaenorth"
# 2 processors and 4 GB of memory.
SIZES="Standard_B2als_v2 Standard_B2s"

stop() {
    echo "$1" >&2
    exit 1
}

group() {
    local name
    name=$(az vm list --query "[?name=='$VM'].resourceGroup | [0]" --output tsv)
    [ -n "$name" ] || stop "No server yet. Create it first: create NAME"
    echo "$name"
}

# Runs a command on the server, without any open port for administration.
on_server() {
    local rg
    rg=$(group)
    az vm run-command invoke --resource-group "$rg" --name "$VM" \
        --command-id RunShellScript --scripts "export HOME=/root; cd $FOLDER && $1" \
        --query "value[0].message" --output tsv
}

address() {
    local rg
    rg=$(group)
    az network public-ip list --resource-group "$rg" --query "[0].dnsSettings.fqdn" --output tsv
}

regions() {
    local allowed region
    allowed=$(az policy assignment list --disable-scope-strict-match --output json 2>/dev/null | jq -r '
        .[] | select((.displayName // .name // "") | test("region|location"; "i"))
        | (.parameters // {})[] | .value | arrays | .[] | strings' | sort -u) || allowed=
    if [ -z "$allowed" ]; then
        echo "$PREFERRED" | tr ' ' '\n'
        return
    fi
    for region in $PREFERRED; do grep -x "$region" <<<"$allowed" || true; done
    grep -vxF "$(tr ' ' '\n' <<<"$PREFERRED")" <<<"$allowed" || true
}

is_offered() { # region size
    [ -n "$(az vm list-skus --location "$1" --size "$2" --resource-type virtualMachines \
        --query "[?name=='$2' && !(restrictions[?type=='Location'])].name" --output tsv 2>/dev/null)" ]
}

is_name_free() { # region name
    local account answer
    account=$(az account show --query id --output tsv)
    answer=$(az rest --method get --query available --output tsv --url \
        "/subscriptions/$account/providers/Microsoft.Network/locations/$1/CheckDnsNameAvailability?domainNameLabel=$2&api-version=2024-05-01" 2>/dev/null) || return 0
    [ "$answer" != false ]
}

create() {
    local name=${1:-} region size site rg log
    [[ $name =~ ^[a-z][a-z0-9-]{1,38}[a-z0-9]$ ]] ||
        stop "Choose a name of 3 to 40 small letters, digits or dashes. Example: create azmy-trading"
    [ -z "$(az vm list --query "[?name=='$VM'].id" --output tsv)" ] ||
        stop "The server already exists: https://$(address)"

    echo "Preparing the Azure account..."
    az provider register --namespace Microsoft.Compute --wait
    az provider register --namespace Microsoft.Network --wait

    log=$(mktemp)
    for region in $(regions); do
        for size in $SIZES; do
            if ! is_offered "$region" "$size"; then
                echo "$region: $size is not offered to this account."
                continue
            fi
            is_name_free "$region" "$name" || stop "The name $name is already used. Choose another one."
            rg="$VM-$region"
            [ "$(az group exists --name "$rg")" = false ] || rg="$rg-$RANDOM"
            site="$name.$region.cloudapp.azure.com"
            echo "$region: creating the server ($size). It takes a few minutes..."
            if az group create --name "$rg" --location "$region" --output none 2>"$log" &&
                az vm create --resource-group "$rg" --name "$VM" --location "$region" \
                    --image Ubuntu2404 --size "$size" --storage-sku StandardSSD_LRS \
                    --admin-username azureuser --generate-ssh-keys --nsg-rule NONE \
                    --public-ip-sku Standard --public-ip-address-dns-name "$name" \
                    --custom-data "$(first_start "$site")" --output none 2>"$log" &&
                az vm open-port --resource-group "$rg" --name "$VM" --port 80,443 --output none 2>"$log"; then
                wait_for "$site"
                return
            fi
            echo "$region: refused by Azure."
            grep -m 1 -i -E "message|error|code" "$log" | cut -c 1-300 || true
            # Only what this attempt created.
            az group delete --name "$rg" --yes --no-wait 2>/dev/null || true
        done
    done
    stop "No region accepted the server. Send a screenshot of these lines."
}

# What the server does by itself when it starts for the first time.
first_start() { # address
    cat <<EOF
#!/bin/sh
export HOME=/root
git clone $REPOSITORY $FOLDER && sh $FOLDER/deploy/setup.sh $1 >/var/log/trading-setup.log 2>&1
EOF
}

wait_for() { # address
    echo "The server exists. It now installs the application by itself, in about 10 minutes."
    echo "This window can be closed. Address: https://$1"
    for _ in $(seq 80); do
        if curl -fsS --max-time 10 --output /dev/null "https://$1/api/v1/health/ready" 2>/dev/null; then
            echo
            echo "Ready: https://$1"
            return
        fi
        printf .
        sleep 15
    done
    echo
    echo "Not ready after 20 minutes. Type the same command with: log"
}

case "${1:-}" in
    create) create "${2:-}" ;;
    admin)
        [[ ${2:-} =~ ^[A-Za-z0-9._-]+$ ]] || stop "Which account? admin USERNAME"
        on_server "docker compose exec -T backend python -m app.cli make-admin $2"
        ;;
    update) on_server "sh deploy/update.sh" ;;
    log) on_server "tail -n 25 /var/log/trading-setup.log; docker compose ps --format 'table {{.Service}}\t{{.Status}}'" ;;
    address) echo "https://$(address)" ;;
    # A server that is only shut down still costs its full price. This releases it.
    stop)
        rg=$(group)
        az vm deallocate --resource-group "$rg" --name "$VM"
        echo "Stopped. The data and the address stay."
        ;;
    start)
        rg=$(group)
        az vm start --resource-group "$rg" --name "$VM"
        echo "Started: https://$(address)"
        ;;
    *) stop "Commands: create NAME, admin USERNAME, address, log, update, stop, start" ;;
esac

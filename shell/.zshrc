# Сначала выводим неоновое лого, пока P10k не перехватил цвета
# Перемешиваем картинки и даем файлу уникальное имя, чтобы обойти кэш fastfetch
if [ -d ~/.config/kitty/panthers ]; then
    images=(~/.config/kitty/panthers/*.(png|jpg|jpeg)(N))
    if (( ${#images} )); then
        # Удаляем старый временный файл, если он остался
        rm -f ~/.config/kitty/images/current_cat_*.png
        # Создаем новое уникальное имя с секундным таймером
        UNIQUE_NAME="current_cat_$(date +%s).png"
        cp "${images[$RANDOM % ${#images} + 1]}" ~/.config/kitty/images/$UNIQUE_NAME
    fi
fi

# Запуск fastfetch, который теперь всегда видит «абсолютно новый» файл
#fastfetch --logo ~/.config/kitty/images/current_cat_*.png --logo-type kitty --logo-preserve-aspect-ratio
fastfetch --logo ~/.config/kitty/images/current_cat_*.png --logo-type kitty --logo-width 28 --logo-height 14
#fastfetch --logo ~/.config/kitty/images/cat.png --logo-type kitty --logo-width 32 --logo-height 15
# Enable Powerlevel10k instant prompt. Should stay close to the top of ~/.zshrc.
# Initialization code that may require console input (password prompts, [y/n]
# confirmations, etc.) must go above this block; everything else may go below.
if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then
  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"
fi

# If you come from bash you might have to change your $PATH.
# export PATH=$HOME/bin:$HOME/.local/bin:/usr/local/bin:$PATH

# Path to your Oh My Zsh installation.
export ZSH="$HOME/.oh-my-zsh"

# Set name of the theme to load --- if set to "random", it will
# load a random theme each time Oh My Zsh is loaded, in which case,
# to know which specific one was loaded, run: echo $RANDOM_THEME
# See https://github.com/ohmyzsh/ohmyzsh/wiki/Themes
ZSH_THEME="powerlevel10k/powerlevel10k"

# Set list of themes to pick from when loading at random
# Setting this variable when ZSH_THEME=random will cause zsh to load
# a theme from this variable instead of looking in $ZSH/themes/
# If set to an empty array, this variable will have no effect.
# ZSH_THEME_RANDOM_CANDIDATES=( "robbyrussell" "agnoster" )

# Uncomment the following line to use case-sensitive completion.
# CASE_SENSITIVE="true"

# Uncomment the following line to use hyphen-insensitive completion.
# Case-sensitive completion must be off. _ and - will be interchangeable.
# HYPHEN_INSENSITIVE="true"

# Uncomment one of the following lines to change the auto-update behavior
# zstyle ':omz:update' mode disabled  # disable automatic updates
# zstyle ':omz:update' mode auto      # update automatically without asking
# zstyle ':omz:update' mode reminder  # just remind me to update when it's time

# Uncomment the following line to change how often to auto-update (in days).
# zstyle ':omz:update' frequency 13

# Uncomment the following line if pasting URLs and other text is messed up.
# DISABLE_MAGIC_FUNCTIONS="true"

# Uncomment the following line to disable colors in ls.
# DISABLE_LS_COLORS="true"

# Uncomment the following line to disable auto-setting terminal title.
# DISABLE_AUTO_TITLE="true"

# Uncomment the following line to enable command auto-correction.
# ENABLE_CORRECTION="true"

# Uncomment the following line to display red dots whilst waiting for completion.
# You can also set it to another string to have that shown instead of the default red dots.
# e.g. COMPLETION_WAITING_DOTS="%F{yellow}waiting...%f"
# Caution: this setting can cause issues with multiline prompts in zsh < 5.7.1 (see #5765)
# COMPLETION_WAITING_DOTS="true"

# Uncomment the following line if you want to disable marking untracked files
# under VCS as dirty. This makes repository status check for large repositories
# much, much faster.
# DISABLE_UNTRACKED_FILES_DIRTY="true"

# Uncomment the following line if you want to change the command execution time
# stamp shown in the history command output.
# You can set one of the optional three formats:
# "mm/dd/yyyy"|"dd.mm.yyyy"|"yyyy-mm-dd"
# or set a custom format using the strftime function format specifications,
# see 'man strftime' for details.
# HIST_STAMPS="mm/dd/yyyy"

# Would you like to use another custom folder than $ZSH/custom?
# ZSH_CUSTOM=/path/to/new-custom-folder

# Which plugins would you like to load?
# Standard plugins can be found in $ZSH/plugins/
# Custom plugins may be added to $ZSH_CUSTOM/plugins/
# Example format: plugins=(rails git textmate ruby lighthouse)
# Add wisely, as too many plugins slow down shell startup.
plugins=(git zsh-autosuggestions zsh-syntax-highlighting fast-syntax-highlighting zsh-autocomplete)

source $ZSH/oh-my-zsh.sh

# User configuration

# export MANPATH="/usr/local/man:$MANPATH"

# You may need to manually set your language environment
# export LANG=en_US.UTF-8

# Preferred editor for local and remote sessions
# if [[ -n $SSH_CONNECTION ]]; then
#   export EDITOR='vim'
# else
#   export EDITOR='nvim'
# fi

# Compilation flags
# export ARCHFLAGS="-arch $(uname -m)"

# Set personal aliases, overriding those provided by Oh My Zsh libs,
# plugins, and themes. Aliases can be placed here, though Oh My Zsh
# users are encouraged to define aliases within a top-level file in
# the $ZSH_CUSTOM folder, with .zsh extension. Examples:
# - $ZSH_CUSTOM/aliases.zsh
# - $ZSH_CUSTOM/macos.zsh
# For a full list of active aliases, run `alias`.
#
# Example aliases
# alias zshconfig="mate ~/.zshrc"
# alias ohmyzsh="mate ~/.oh-my-zsh"

# To customize prompt, run `p10k configure` or edit ~/.p10k.zsh.
#fastfetch --logo ~/.config/kitty/images/cat.png --logo-type kitty --logo-width 32 --logo-height 15
[[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh
#fastfetch
alias p_chat="tmux new-session -A -s pepelac_chat 'w3m -o inline_img_protocol=3 https://google.com'"
alias tvreal="python3 ~/.config/awesome/my_widgets/get_real_tv.py"
alias tvplay="python3 ~/.config/awesome/my_widgets/get_tv_player.py"
alias tvlock="rm -f /tmp/get_real_tv.lock /tmp/get_tv_player.lock && echo '🔓 Блокировки пульта успешно сняты!'"
alias awfix="awesome-client 'package.loaded[\"iptv\"] = nil' && echo '🔄 Кэш Lua-телека очищен в ОЗУ!'"
alias logs="tail -f ~/.cache/awesome/stdout.log 2>/dev/null || journalctl -g awesome --user -n 50 -f"alias croned="EDITOR='subl -w' crontab -e"
alias croned="EDITOR='subl -w' crontab -e"
alias mp="ncmpcpp"
alias ipt="sudo iptables -L -n -v --line-numbers"
alias iptw="sudo watch iptables -nvL"
alias sysup="sudo cl-update"
alias aurup="yay -Sua --noconfirm"
alias fullup="sudo cl-update && echo '🚀 Система Calculate Linux успешно обновлена!'"
alias tvicons="python3 ~/.config/awesome/my_widgets/get_tv_icons.py"alias ssd='sudo modprobe drivetemp && awesome-client "awesome.restart()"'
alias ssd="sudo modprobe drivetemp && awesome-client 'awesome.restart()'"
# Тотальная генеральная уборка Чебурашки в один клик
alias clean-pepelac='echo "🚀 Запускаю тотальную зачистку трюмов Пепелаца..." && sudo emerge --depclean -a && sudo eclean-dist -d && sudo eclean-pkg -d && echo "🧹 Уборка завершена!" && df -h /'
alias mycron="export EDITOR=geany; crontab -e"
alias rootcron="sudo env EDITOR=geany crontab -e"
alias rk="sudo rkhunter --check --sk"
alias jur="sudo journalctl -k --no-pager | grep "IPTABLES TRAFFIC" | tail -n 20"
alias fire="firefox -ProfileManager"
# Климат-контроль пепелаца
cc() {
    echo "powersave" | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor > /dev/null
    echo -e "❄️  Режим \033[1;36mCOLD\033[0m активирован. За бортом легчает!"
    echo -e "🌡️  Текущая температура CPU: \033[1;31m$(cat /sys/class/thermal/thermal_zone0/temp | sed 's/...$/°C/')\033[0m"
}

tt() {
    echo "schedutil" | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor > /dev/null
    echo -e "🚀 Режим \033[1;33mTURBO\033[0m активирован. Турбины к бою!"
    echo -e "🌡️  Текущая температура CPU: \033[1;31m$(cat /sys/class/thermal/thermal_zone0/temp | sed 's/...$/°C/')\033[0m"
}

# eval "$(mcfly init zsh)"
export QT_QPA_PLATFORMTHEME=qt5ct
alias rain='~/rain.sh'
alias rain='python ~/rain.py'

local _, TF = ...
local last
local function readable(value)
    return not issecretvalue or not issecretvalue(value)
end
local function whisperWindow(box)
    if not WIM or not WIM.db or not WIM.db.enabled or not box or not box.GetParent then return end
    -- WIM's multiline skin reparents the input to a scroll frame.
    local window=box.parentWindow or box:GetParent()
    if window and window.type=="whisper" and window.widgets and window.widgets.msg_box==box then
        return window
    end
end

function TF.activeChatBox()
    local focus=GetCurrentKeyBoardFocus and GetCurrentKeyBoardFocus()
    if not GetCurrentKeyBoardFocus then focus=WIM and WIM.EditBoxInFocus end
    if whisperWindow(focus) and focus:HasFocus() and focus:IsVisible() then return focus end
    if focus and focus.chatFrame and focus.chatFrame.editBox==focus and focus.GetChatType then return focus end
    local box=ChatFrameUtil.GetActiveWindow()
    if box and box.GetChatType and (not focus or focus==box) then return box end
end

local function context(box)
    local window=whisperWindow(box)
    if window then
        if window.isBN then
            local id=window.bn and window.bn.id
            if readable(id) and type(id)=="number" and id>0 then
                return {kind="BN_WHISPER",target=id,wim=true,window=window}
            end
            return
        end
        local target=window.theUser
        if readable(target) and type(target)=="string" and target~="" then return {kind="WHISPER",target=target,wim=true} end
        return
    end
    if not box.GetChatType then return end
    local kind = box:GetChatType()
    if not readable(kind) or not TF.labels[kind] or kind=="BN_WHISPER" then return end
    local dest = {kind=kind}
    if kind == "WHISPER" then
        dest.target = box:GetTellTarget()
        if not readable(dest.target) or not dest.target or dest.target == "" then return end
    elseif kind == "CHANNEL" then
        local target = box:GetChannelTarget()
        if not readable(target) then return end
        local id, name = GetChannelName(target)
        if not readable(id) or not readable(name) or not id or id == 0 or not name then return end
        dest.target, dest.channel = name, id
    end
    return dest
end

TF.context = context
function TF.remember(box)
    -- Only routing metadata lives in memory for this login.
    last = context(box)
end

function TF.available(dest)
    if not dest then return false end
    local kind = dest.kind
    if kind == "CHANNEL" then
        local id, name = GetChannelName(dest.target or "")
        return readable(id) and readable(name) and id and id > 0 and name == dest.target
    elseif kind == "BN_WHISPER" then
        local box=dest.window and dest.window.widgets and dest.window.widgets.msg_box
        local actual=box and context(box)
        return actual and actual.kind==kind and actual.target==dest.target
    elseif kind == "WHISPER" then return readable(dest.target) and type(dest.target) == "string" and dest.target ~= ""
    elseif kind == "PARTY" then return IsInGroup(LE_PARTY_CATEGORY_HOME)
    elseif kind == "RAID" then return IsInRaid(LE_PARTY_CATEGORY_HOME)
    elseif kind == "INSTANCE_CHAT" then return IsInGroup(LE_PARTY_CATEGORY_INSTANCE)
    elseif kind == "GUILD" then return IsInGuild() and C_GuildInfo.CanSpeakInGuildChat()
    elseif kind == "OFFICER" and IsInGuild() then
        local guid = UnitGUID("player")
        if not readable(guid) or not guid then return false end
        local rank = C_GuildInfo.GetGuildRankOrder(guid)
        if not readable(rank) or not rank or rank < 1 then return false end
        -- The fourth rank flag is permission to speak in officer chat.
        local permissions = C_GuildInfo.GuildControlGetRankFlags(rank)
        return permissions and permissions[4] == true
    end
    return kind == "SAY" or kind == "YELL"
end

function TF.resolveDestination(dest)
    if dest and dest.kind == "LAST" then dest = last end
    if TF.available(dest) then return dest end
end

local function setDestination(box,dest)
    box:SetChatType(dest.kind)
    if dest.kind == "WHISPER" then box:SetTellTarget(dest.target)
    elseif dest.kind == "CHANNEL" then box:SetChannelTarget(dest.target) end
    box:UpdateHeader()
end

local function markIfMatched(box,dest)
    if not TF.markOpened or not box:HasFocus() or TF.activeChatBox()~=box then return end
    local actual=context(box)
    if actual and actual.kind==dest.kind and actual.target==dest.target then TF.markOpened() end
end

local function prepare(dest)
    if not TF.db.enabled then return end
    if InCombatLockdown() then
        TF.notice("Use the native chat box in combat.", "In combattimento usa la chat di gioco.")
        return
    end
    local active = TF.activeChatBox()
    if active and active:HasFocus() then
        if not context(active) or active:IsPassword() or active:IsSecureText() or active:IsInIMECompositionMode() or not readable(active:GetText()) or active:GetText():match("^%s*/") then
            TF.notice("Choose a normal chat draft before pasting.", "Prima di incollare scegli una normale chat.")
            return
        end
        active:HighlightText(0,0)
        active:SetCursorPosition(#active:GetText())
        if TF.prepareAppend then TF.prepareAppend(active) end
        return
    end
    if GetCurrentKeyBoardFocus and GetCurrentKeyBoardFocus() then return end
    dest = TF.resolveDestination(dest)
    if not dest then TF.choose(); return end
    if dest.kind=="BN_WHISPER" or (dest.kind=="WHISPER" and WIM and WIM.db and WIM.db.enabled and WIM.GetWhisperWindowByUser and
        (dest.wim or WIM.db.pop_rules and WIM.db.pop_rules.whisper and WIM.db.pop_rules.whisper.intercept)) then
        local window=dest.window or WIM.GetWhisperWindowByUser(dest.target)
        local box=window and window.widgets and window.widgets.msg_box
        if whisperWindow(box)~=window or not box or not readable(box:GetText()) or box:GetText()~="" then
            TF.notice("Open the intended chat yourself to preserve its draft.", "Apri la chat desiderata per mantenere la bozza.")
            return
        end
        window:Pop(true,true)
        markIfMatched(box,dest)
        return
    end
    local box = ChatFrameUtil.ChooseBoxForSend(DEFAULT_CHAT_FRAME)
    -- Avoid repurposing hidden drafts or a dedicated whisper tab.
    if not box or box.disableActivate or not readable(box:GetText()) or box:GetText() ~= "" or
       box.chatFrame and (box.chatFrame.isTemporary or box.chatFrame.privateMessageList) then
        TF.notice("Open the intended chat yourself to preserve its draft.", "Apri la chat desiderata per mantenere la bozza.")
        return
    end
    if TF.padMode() then
        TF.queuePadChat(box,dest)
        return
    end
    ChatFrameUtil.ActivateChat(box)
    if not box:HasFocus() then return end
    setDestination(box,dest)
    markIfMatched(box,dest)
end
function TF.finishPadChat(box,dest)
    if InCombatLockdown() or not TF.db.enabled or not box:HasFocus() or box~=TF.activeChatBox() or not readable(box:GetText())
        or box:GetText()~="" or not TF.available(dest) then return end
    setDestination(box,dest)
    markIfMatched(box,dest)
end
TF.prepare = prepare
function TF.defaultDestination()
    if TF.padMode() then return TF.padDestination or {kind="ASK"} end
    return {kind=TF.db.destination}
end
function TalkingForever_OpenDraft()
    if TF.companionReady and TF.db.enabled then prepare(TF.defaultDestination()) end
end

function TalkingForever_RepeatDraft()
    if TF.companionReady and TF.available(last) then prepare(last) end
end

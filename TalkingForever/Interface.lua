local addonName, TF = ...
local t = TF.t
local categories = {"ASK","LAST","SAY","YELL","PARTY","RAID","GUILD","OFFICER","INSTANCE_CHAT"}
local panel, minimap, popup, category
local companionURL = "https://github.com/trevonerd/talking-forever/releases"
local companionDialog = "TALKINGFOREVER_COMPANION_SETUP"

local gamepadMode=TF.padMode
local function gamepadOptions()
    TF.notice("Open Game Menu → Options → AddOns → Talking Forever.",
              "Apri Menu di gioco → Opzioni → AddOn → Talking Forever.")
end

StaticPopupDialogs[companionDialog] = {
    text="|cffffcc66Talking Forever|r\n\n"..t("Start the Windows companion to dictate. If you need to install it, copy the download link below.",
        "Avvia la companion Windows per dettare. Se devi installarla, copia il link qui sotto."),
    subText=t("Select the link and press Ctrl+C. Open the address in your browser.",
        "Seleziona il link, premi Ctrl+C e aprilo nel browser."),
    button1=t("Select link","Seleziona link"),
    button2=CLOSE,
    hasEditBox=true,
    editBoxWidth=380,
    maxLetters=255,
    timeout=0,
    whileDead=true,
    hideOnEscape=true,
    OnShow=function(dialog)
        local box=dialog:GetEditBox()
        box:SetText(companionURL)
        box:ClearFocus()
    end,
    OnAccept=function(dialog)
        local box=dialog:GetEditBox()
        box:SetText(companionURL)
        box:SetFocus()
        box:HighlightText()
        return true
    end,
    EditBoxOnEscapePressed=StaticPopup_StandardEditBoxOnEscapePressed,
}

local setupShown = false
local function showSetup()
    if InCombatLockdown() then return end
    local dialog = StaticPopup_FindVisible(companionDialog) or StaticPopup_Show(companionDialog)
    if dialog then setupShown = true end
    return dialog
end

local function hideSetup()
    if StaticPopup_FindVisible(companionDialog) then StaticPopup_Hide(companionDialog) end
end

local function remindSetup(wait)
    if TF.companionReady or setupShown then return end
    if not TF.companionProbeSince or GetTime()-TF.companionProbeSince<wait
        or InCombatLockdown() or GetCurrentKeyBoardFocus()
        or IsModifierKeyDown() or IsMouseButtonDown() or not showSetup() then
        C_Timer.After(1,function() remindSetup(wait) end)
    end
end
function TF.choosingDestination()
    return (TF.padPicker and TF.padPicker:IsShown()) or (popup and popup:IsShown())
end
local function label(parent, text, x, y, font)
    local s = parent:CreateFontString(nil,"ARTWORK",font or "GameFontHighlight")
    s:SetPoint("TOPLEFT",x,y)
    s:SetText(text)
    return s
end
local function button(parent, text, x, y, w, action)
    local b = CreateFrame("Button",nil,parent,"UIPanelButtonTemplate")
    b:SetPoint("TOPLEFT",x,y)
    b:SetSize(w,26)
    b:SetText(text)
    b:SetScript("OnClick",action)
    return b
end
function TF.choose()
    if InCombatLockdown() or not TF.db.enabled then return end
    if gamepadMode() then TF.choosePadDestination(); return end
    if not popup then
        popup = CreateFrame("Frame",nil,UIParent,"BackdropTemplate")
        popup:Hide()
        popup:SetSize(330,338)
        popup:SetPoint("CENTER")
        popup:SetFrameStrata("DIALOG")
        popup:EnableMouse(true)
        popup:SetBackdrop({bgFile="Interface\\DialogFrame\\UI-DialogBox-Background",edgeFile="Interface\\DialogFrame\\UI-DialogBox-Border",edgeSize=24,insets={left=5,right=5,top=5,bottom=5}})
        label(popup,t("Choose a chat destination","Scegli una destinazione"),18,-20,"GameFontNormalLarge")
        local routes={}
        for i=3,#categories do
            local kind=categories[i]
            routes[kind]=button(popup,TF.labels[kind],18+((i-3)%2)*150,-50-math.floor((i-3)/2)*30,144,function()
                if not TF.available({kind=kind}) then return end
                popup:Hide()
                TF.prepare({kind=kind})
            end)
        end
        local target=CreateFrame("EditBox",nil,popup,"InputBoxTemplate")
        target:SetPoint("TOPLEFT",23,-214)
        target:SetSize(280,25)
        target:SetAutoFocus(false)
        target:SetMaxLetters(80)
        local function cancel()
            popup:Hide()
            if TF.micAction then TF.micAction(2) end
        end
        target:SetScript("OnEscapePressed",cancel)
        label(popup,t("Player name or joined channel name / number","Nome del giocatore o nome / numero del canale"),19,-188)
        local function typedDestination(kind)
            local value=strtrim(target:GetText())
            if value=="" then return end
            if kind=="CHANNEL" then
                local query=value
                if value:match("^%d+$") then
                    query=tonumber(value)
                    if query<1 or query>2147483647 then return end
                end
                local id,name=GetChannelName(query)
                if issecretvalue and (issecretvalue(id) or issecretvalue(name)) then return end
                if id and id>0 and name then return {kind=kind,target=name} end
            elseif not value:find("[%s/|]") and not value:match("^%d") then
                return {kind=kind,target=value}
            end
        end
        local function addressed(kind)
            local dest=typedDestination(kind)
            if not dest then return end
            popup:Hide()
            TF.prepare(dest)
        end
        local whisper=button(popup,TF.labels.WHISPER,18,-248,144,function() addressed("WHISPER") end)
        local channel=button(popup,TF.labels.CHANNEL,168,-248,144,function() addressed("CHANNEL") end)
        button(popup,CLOSE,18,-291,120,cancel)
        local function updateAddressed()
            whisper:SetEnabled(typedDestination("WHISPER")~=nil)
            channel:SetEnabled(typedDestination("CHANNEL")~=nil)
        end
        local function refresh()
            if not popup:IsShown() then return end
            for kind,control in pairs(routes) do
                control:SetEnabled(TF.available({kind=kind}) and true or false)
            end
            updateAddressed()
        end
        popup:RegisterEvent("GROUP_ROSTER_UPDATE")
        popup:RegisterEvent("PLAYER_GUILD_UPDATE")
        popup:RegisterEvent("GUILD_RANKS_UPDATE_ACTIVE_PLAYER")
        popup:RegisterEvent("GUILD_ROSTER_UPDATE")
        popup:RegisterEvent("CHANNEL_UI_UPDATE")
        popup:SetScript("OnEvent",refresh)
        popup:SetScript("OnShow",refresh)
        target:SetScript("OnTextChanged",updateAddressed)
        popup:SetScript("OnHide",function() target:ClearFocus(); target:SetText("") end)
    end
    popup:Show()
end
function TalkingForever_Settings()
    if InCombatLockdown() then return end
    if gamepadMode() then gamepadOptions()
    elseif category then Settings.OpenToCategory(category:GetID()) end
end

local gamepadMacros={
    ptt={name="TF P",previous="TF Push-to-Talk",command="gamepadptt",marker="# Talking Forever: Push-to-Talk",icon=1035050},
    continuous={name="TF C",previous="TF Continuous",command="gamepadcontinuous",marker="# Talking Forever: Continuous",icon=134331},
}
local oldGamepadIcon="Interface\\AddOns\\TalkingForever\\Microphone"
local hookedBar, heldIndex, heldDevice, heldButton, gamepadListening, holdDeadline
local function resetGamepad()
    if heldIndex or gamepadListening then TF.gamepadAction(5) end
    heldIndex,heldDevice,heldButton,gamepadListening=nil,nil,nil,nil
end
local function actionMacro(index)
    if index and index>0 then
        local body=GetMacroBody(index)
        if body then return body:match("^%s*(.-)%s*$") end
    end
end
local function migrateGamepadMacro(spec)
    if InCombatLockdown() or not (GetMacroIndexByName and EditMacro and GetMacroBody) then return end
    if (GetMacroIndexByName(spec.name) or 0)>0 then return end
    local index=GetMacroIndexByName(spec.previous)
    local body=actionMacro(index)
    if body==spec.marker or body=="/tf "..spec.command then
        local ok=pcall(EditMacro,index,spec.name,nil,spec.marker)
        return ok and (GetMacroIndexByName(spec.name) or 0)>0
    end
end
local function trackHeldButton(index)
    if not (C_GamePad and C_GamePad.ButtonBindingToIndex and C_GamePad.GetDeviceMappedState and C_GamePad.GetActiveDeviceID and GetBindingKey) then return end
    local key=GetBindingKey("GAMEPADACTIONBUTTON"..index,1)
    local buttonIndex=key and C_GamePad.ButtonBindingToIndex(key)
    if not buttonIndex then return end
    local device=C_GamePad.GetActiveDeviceID()
    local state=device and C_GamePad.GetDeviceMappedState(device)
    if state and state.buttons and state.buttons[buttonIndex]==true then return device,buttonIndex end
end
local function hookGamepadBar()
    local bar=GamepadMainActionBarFrame
    if not bar or not bar.PressActionButton or not hooksecurefunc then return end
    if hookedBar==bar then return true end
    local ok=pcall(hooksecurefunc,bar,"PressActionButton",function(self,index,which,down)
        if not TF.gamepadAction or not TF.companionReady or not TF.db.enabled or not gamepadMode() or InCombatLockdown()
            or which and which~="LeftButton" then return end
        if not down then
            if heldIndex==index then
                heldIndex,heldDevice,heldButton,holdDeadline=nil,nil,nil,nil
                TF.gamepadAction(2)
            end
            return
        end
        -- Blizzard retains the pressed button across action-bar layer changes.
        local owners=self.buttonOwners and self.buttonOwners[index]
        local owner=owners and owners.LeftButton
        if not owner or owner.isGamepadPossessBarButton then return end
        local kind,macro=GetActionInfo(owner:GetID())
        local body=kind=="macro" and actionMacro(macro)
        if body==gamepadMacros.ptt.marker and not heldIndex then
            heldIndex=index
            heldDevice,heldButton=trackHeldButton(index)
            -- Unmapped slots still get normal key-up, but must never latch forever.
            if not heldDevice then holdDeadline=GetTime()+27 end
            TF.gamepadAction(1)
        elseif body==gamepadMacros.continuous.marker then
            gamepadListening=not gamepadListening
            TF.gamepadAction(3)
        end
    end)
    if ok then hookedBar=bar; return true end
end
local function prepareGamepadAction(action)
    if InCombatLockdown() then
        return t("Leave combat to prepare a Gamepad action.","Esci dal combattimento per preparare un’azione Gamepad.")
    end
    if not (GetMacroIndexByName and CreateMacro and GetMacroBody) then
        return t("Gamepad actions are unavailable in this WoW session.","Le azioni Gamepad non sono disponibili in questa sessione di WoW.")
    end
    local spec=gamepadMacros[action]
    if migrateGamepadMacro(spec)==false then
        return t("WoW could not rename the Gamepad macro.","WoW non ha potuto rinominare la macro Gamepad.")
    end
    local body=spec.marker
    local index=GetMacroIndexByName(spec.name)
    if index and index>0 then
        local existing=actionMacro(index)
        local oldBody=existing=="/tf "..spec.command
        if existing~=body and not oldBody then
            return t("Rename your existing macro “","Rinomina la macro esistente «")..spec.name..t("” and try again.","» e riprova.")
        end
        local icon
        if GetMacroInfo then
            local _,currentIcon=GetMacroInfo(index)
            if not currentIcon or currentIcon==0 or type(currentIcon)=="string" and currentIcon:lower()==oldGamepadIcon:lower() then
                icon=spec.icon
            end
        end
        if oldBody or icon then
            local ok,updated
            if EditMacro then ok,updated=pcall(EditMacro,index,nil,icon,body) end
            if not (ok and updated and actionMacro(updated)==body) then
                return t("WoW could not update the Gamepad action.","WoW non ha potuto aggiornare l’azione Gamepad.")
            end
        end
    else
        local accountMacros=GetNumMacros and GetNumMacros()
        local limit=Constants and Constants.MacroConsts and Constants.MacroConsts.MAX_ACCOUNT_MACROS
        if accountMacros and limit and accountMacros>=limit then
            return t("Free an account macro slot and try again.","Libera uno slot per le macro dell’account e riprova.")
        end
        local ok
        ok,index=pcall(CreateMacro,spec.name,spec.icon,body,false)
        if not (ok and index and index>0) then
            return t("WoW could not create the Gamepad action.","WoW non ha potuto creare l’azione Gamepad.")
        end
    end
    return t("In WoW’s Macros window, drag “","Nella finestra Macro di WoW, trascina «")..spec.name..
        t("” onto an empty Gamepad slot, or select it and press X to bind.","» su uno slot Gamepad libero, oppure selezionala e premi X per assegnarla.")
end

-- Match the outward offset used by other minimap buttons.
local mapButtonOffset=5
local corners={
    SQUARE="0000", ["CORNER-TOPLEFT"]="0001", ["CORNER-TOPRIGHT"]="0010",
    ["CORNER-BOTTOMLEFT"]="0100", ["CORNER-BOTTOMRIGHT"]="1000",
    ["SIDE-LEFT"]="0101", ["SIDE-RIGHT"]="1010", ["SIDE-TOP"]="0011",
    ["SIDE-BOTTOM"]="1100", ["TRICORNER-TOPLEFT"]="0111", ["TRICORNER-TOPRIGHT"]="1011",
    ["TRICORNER-BOTTOMLEFT"]="1101", ["TRICORNER-BOTTOMRIGHT"]="1110",
}
local function placeMapButton()
    local angle=math.rad(TF.db.mapAngle or 225)
    local dx,dy=math.cos(angle),math.sin(angle)
    local w=Minimap:GetWidth()/2+mapButtonOffset
    local h=Minimap:GetHeight()/2+mapButtonOffset
    local shape=corners[GetMinimapShape and GetMinimapShape() or "ROUND"]
    local corner=1+(dx<0 and 1 or 0)+(dy>0 and 2 or 0)
    local radius
    if shape and shape:sub(corner,corner)=="0" then
        radius=1/math.max(math.abs(dx)/w,math.abs(dy)/h)
    else
        radius=1/math.sqrt((dx/w)^2+(dy/h)^2)
    end
    minimap:ClearAllPoints()
    minimap:SetPoint("CENTER",Minimap,"CENTER",dx*radius,dy*radius)
end
local function dragMapButton()
    local cx,cy=Minimap:GetCenter()
    if not cx or not cy then return end
    local x,y=GetCursorPosition()
    local scale=Minimap:GetEffectiveScale()
    local dx,dy=x/scale-cx,y/scale-cy
    local distance=math.sqrt(dx*dx+dy*dy)
    if distance<1 then return end
    TF.db.mapAngle=math.deg(math.atan2(dy,dx))
    placeMapButton()
end
local function setup()
    TalkingForeverDB = type(TalkingForeverDB) == "table" and TalkingForeverDB or {}
    TF.db = TalkingForeverDB
    if TF.db.enabled == nil then TF.db.enabled = true end
    if type(TF.db.mapAngle) ~= "number" then TF.db.mapAngle=nil end
    TF.db.mapGap=nil
    TF.db.destination="ASK"
    TF.db.padDestination=nil
    TF.padDestination={kind="ASK"}
    local mic=CreateFrame("Button","TalkingForeverMicrophone",UIParent)
    mic:SetSize(40,40)
    mic:SetFrameStrata("LOW")
    mic:SetClampedToScreen(true)
    mic:SetMovable(true)
    local function slotTexture(layer, atlas, fallback)
        local texture=mic:CreateTexture(nil,layer)
        texture:SetAllPoints()
        if C_Texture and C_Texture.GetAtlasInfo(atlas) then texture:SetAtlas(atlas)
        elseif fallback then texture:SetTexture(fallback)
        else texture:SetColorTexture(.07,.05,.03,.97) end
        return texture
    end
    slotTexture("BACKGROUND","UI-HUD-ActionBar-IconFrame-Background")
    mic:SetNormalTexture(slotTexture("OVERLAY","UI-HUD-ActionBar-IconFrame","Interface\\Buttons\\UI-Quickslot2"))
    mic:SetPushedTexture(slotTexture("OVERLAY","UI-HUD-ActionBar-IconFrame-Down","Interface\\Buttons\\UI-Quickslot-Depress"))
    mic:SetHighlightTexture(slotTexture("HIGHLIGHT","UI-HUD-ActionBar-IconFrame-Mouseover","Interface\\Buttons\\ButtonHilight-Square"))
    mic:GetHighlightTexture():SetAlpha(.65)

    local channelTag=CreateFrame("Frame",nil,mic,"BackdropTemplate")
    channelTag:SetHeight(16)
    channelTag:SetPoint("BOTTOM",mic,"TOP",0,3)
    channelTag:SetClampedToScreen(true)
    channelTag:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",edgeFile="Interface\\Tooltips\\UI-Tooltip-Border",
        edgeSize=7,insets={left=2,right=2,top=2,bottom=2}})
    channelTag:SetBackdropColor(.06,.052,.04,.96)
    local channelText=channelTag:CreateFontString(nil,"OVERLAY","GameFontHighlightSmall")
    channelText:SetPoint("LEFT",7,0)
    channelText:SetPoint("RIGHT",-7,0)
    channelText:SetJustifyH("CENTER")
    channelText:SetWordWrap(false)
    channelTag:Hide()
    local shownRoute, shownDraft, shownPaused, shownLabel, shownColor
    local above=true
    local function showMicDestination(route, hasActiveChat, paused, selected)
        shownDraft=route~=nil and not selected
        shownPaused=paused
        local blocked=not TF.db.enabled or InCombatLockdown() or (hasActiveChat and not route)
        shownRoute=selected or route
        if not blocked and not shownRoute then shownRoute=TF.resolveDestination(TF.defaultDestination()) end
        local name,key
        if shownRoute then
            name=shownRoute.kind=="CHANNEL" and shownRoute.target or TF.labels[shownRoute.kind]
            key=shownRoute.channel and "CHANNEL"..shownRoute.channel or shownRoute.kind
        elseif not blocked then
            name=t("Choose channel","Scegli canale")
        end
        if name~=shownLabel or key~=shownColor then
            shownLabel,shownColor=name,key
            if name then
                channelText:SetText(name)
                channelTag:SetWidth(math.max(32,math.min(104,14+channelText:GetUnboundedStringWidth())))
                local color=key and ChatTypeInfo and ChatTypeInfo[key]
                local r,g,b=.98,.80,.55
                if color then r,g,b=color.r,color.g,color.b end
                channelText:SetTextColor(.54+.46*r,.54+.46*g,.52+.46*b)
                channelTag:SetBackdropBorderColor(.24+.3*r,.21+.3*g,.17+.3*b,.85)
            end
            channelTag:SetShown(name~=nil)
        end
        local top=mic:GetTop()
        if top then
            local hasRoom=UIParent:GetTop()-top>=19
            if above~=hasRoom then
                above=hasRoom
                channelTag:ClearAllPoints()
                if above then channelTag:SetPoint("BOTTOM",mic,"TOP",0,3)
                else channelTag:SetPoint("TOP",mic,"BOTTOM",0,-3) end
            end
        end
    end
    showMicDestination(nil,false)
    local function placeMic()
        mic:ClearAllPoints()
        local x,y=TF.db.micX,TF.db.micY
        if type(x)=="number" and type(y)=="number" and x>=0 and x<=1 and y>=0 and y<=1 then
            mic:SetPoint("CENTER",UIParent,"BOTTOMLEFT",x*UIParent:GetWidth(),y*UIParent:GetHeight())
        else
            mic:SetPoint("RIGHT",UIParent,"RIGHT",-52,0)
        end
    end
    placeMic()
    UIParent:HookScript("OnSizeChanged",placeMic)
    mic:Hide()
    panel = CreateFrame("Frame")
    panel.name = "Talking Forever"
    label(panel,"Talking Forever",20,-20,"GameFontNormalHuge")
    local info=label(panel,"",20,-60)
    info:SetWidth(475)
    info:SetJustifyH("LEFT")
    local function check(key,en,it,y,changed)
        local c=CreateFrame("CheckButton",nil,panel,"UICheckButtonTemplate")
        c:SetPoint("TOPLEFT",18,y)
        c:SetChecked(TF.db[key])
        local s=label(panel,t(en,it),57,y-9)
        c:SetScript("OnClick",function(self)
            TF.db[key]=self:GetChecked() and true or false
            if changed then changed() end
        end)
    end
    check("enabled","Let Talking Forever open and fill WoW chat","Consenti a Talking Forever di aprire la chat e scriverci",-113)
    local function updateMicrophones()
        mic:SetShown(TF.companionReady and not TF.db.hideMic or false)
        minimap:SetShown(not TF.db.hideMap)
        if TF.companionReady then
            info:SetText(t("Click the floating microphone to open chat and dictate. Review the message, then press Enter to send.",
                "Fai clic sul microfono mobile per aprire la chat e dettare. Controlla il messaggio e premi Invio per inviarlo."))
        else
            info:SetText(t("Start the Windows companion to enable voice dictation.",
                "Avvia la companion Windows per attivare la dettatura."))
        end
    end
    check("hideMap","Hide minimap button","Nascondi il pulsante minimappa",-145,updateMicrophones)
    check("hideMic","Hide floating microphone","Nascondi il microfono mobile",-177,updateMicrophones)
    button(panel,t("Download companion","Scarica la companion"),265,-177,205,showSetup)
    label(panel,t("Chat destination for this session","Destinazione chat per questa sessione"),20,-234,"GameFontNormalLarge")
    local menu=CreateFrame("DropdownButton",nil,panel,"WowStyle1DropdownTemplate")
    menu:SetPoint("TOPLEFT",20,-262)
    menu:SetWidth(238)
    local help=label(panel,"",20,-300)
    help:SetWidth(470)
    help:SetJustifyH("LEFT")
    local padDestination
    local function updateDestination()
        local dest=TF.defaultDestination()
        local choice=dest.kind
        if padDestination then padDestination:SetText(dest.target or TF.labels[choice]) end
        if choice=="LAST" then
            help:SetText(t("Reopens the last channel or player you wrote to since login or /reload. If unavailable, you choose again.",
                "Riapre l’ultimo canale o giocatore a cui hai scritto dopo l’accesso o /reload. Se non è disponibile, scegli di nuovo."))
        elseif choice=="ASK" then
            help:SetText(t("Choose the channel or whisper recipient each time. An open chat keeps its recipient.",
                "Ogni volta scegli un canale o il destinatario di un sussurro. Una chat già aperta mantiene il destinatario."))
        else
            help:SetText(t("Used when chat is closed. If this channel is unavailable, you can choose another.",
                "Vale a chat chiusa. Se questo canale non è disponibile, puoi sceglierne un altro."))
        end
    end
    local disabledHint={
        LAST=t("Send a chat message to make its destination available.","Invia un messaggio in chat per poter riusare la sua destinazione."),
        PARTY=t("Requires a party.","Richiede un gruppo."),
        RAID=t("Requires a raid.","Richiede un'incursione."),
        GUILD=t("Requires permission to write in guild chat.","Richiede il permesso di scrivere nella chat di gilda."),
        OFFICER=t("Requires permission to write in officer chat.","Richiede il permesso di scrivere nella chat degli ufficiali."),
        INSTANCE_CHAT=t("Requires an instance group.","Richiede un gruppo d'istanza."),
    }
    local function canChoose(kind)
        return kind=="ASK" or TF.resolveDestination({kind=kind})~=nil
    end
    local function destinationChoices(root)
        for _,kind in ipairs(categories) do
            local radio=root:CreateRadio(TF.labels[kind],function(value) return TF.db.destination==value end,function(value)
                if not canChoose(value) then return end
                TF.db.destination=value
                updateDestination()
                menu:Update()
            end,kind)
            local hint=disabledHint[kind]
            if hint then
                radio:SetEnabled(function() return canChoose(kind) end)
                radio:SetOnEnter(function(frame,description)
                    if canChoose(kind) then return end
                    MenuUtil.ShowTooltipEx(frame,description:GetTooltipFrame(),function(tooltip)
                        tooltip:SetText(hint,nil,nil,nil,nil,true)
                    end)
                end)
            end
        end
    end
    menu:SetDefaultText(TF.labels[TF.db.destination])
    menu:SetupMenu(function(_,root) destinationChoices(root) end)
    padDestination=button(panel,TF.labels[TF.db.destination],20,-262,238,function()
        local current=0
        for i,kind in ipairs(categories) do if kind==TF.padDestination.kind then current=i; break end end
        for offset=1,#categories do
            local kind=categories[(current+offset-1)%#categories+1]
            if canChoose(kind) then
                TF.padDestination={kind=kind}
                updateDestination()
                menu:Update()
                break
            end
        end
    end)
    padDestination:Hide()
    local panelPad
    local function refreshPanel()
        local pad=gamepadMode() and true or false
        panelPad=pad
        updateDestination()
        menu:SetShown(not pad)
        padDestination:SetShown(pad)
    end
    panel:HookScript("OnShow",refreshPanel)
    local function showDestinationMenu(owner)
        if InCombatLockdown() then return end
        if gamepadMode() then gamepadOptions(); return end
        GameTooltip:Hide()
        MenuUtil.CreateContextMenu(owner,function(_,root)
            root:CreateTitle(t("Automatic chat destination","Destinazione automatica"))
            destinationChoices(root)
            if owner==mic then
                root:CreateDivider()
                root:CreateCheckbox(t("Lock microphone position","Blocca posizione"),function() return TF.db.lockMic end,
                    function() TF.db.lockMic=not TF.db.lockMic end)
                root:CreateButton(t("Reset microphone position","Ripristina posizione"),function()
                    TF.db.micX,TF.db.micY=nil,nil
                    placeMic()
                end)
            end
        end)
    end
    mic:RegisterForClicks("LeftButtonUp","RightButtonUp","MiddleButtonUp")
    mic:RegisterForDrag("LeftButton")
    local micDragged,micMoving=false,false
    mic:SetScript("OnMouseDown",function() micDragged=false end)
    mic:SetScript("OnDragStart",function(self)
        micDragged=true
        if TF.db.lockMic then return end
        micMoving=true
        GameTooltip:Hide()
        self:StartMoving()
    end)
    local function stopMicDrag(self)
        if not micMoving then return end
        micMoving=false
        self:StopMovingOrSizing()
        local x,y=self:GetCenter()
        local left,bottom=UIParent:GetLeft(),UIParent:GetBottom()
        local width,height=UIParent:GetSize()
        if x and y and left and bottom and width>0 and height>0 then
            TF.db.micX=math.max(0,math.min(1,(x-left)/width))
            TF.db.micY=math.max(0,math.min(1,(y-bottom)/height))
            placeMic()
        end
    end
    mic:SetScript("OnDragStop",stopMicDrag)
    mic:SetScript("OnHide",stopMicDrag)
    mic:SetScript("OnClick",function(self,which)
        if micDragged then micDragged=false; return end
        if InCombatLockdown() then return end
        if which=="RightButton" then showDestinationMenu(self)
        elseif which=="MiddleButton" then TF.micAction(3)
        elseif not TF.db.enabled then
            TF.notice("Enable chat integration in Talking Forever settings.","Abilita l’integrazione della chat nelle impostazioni di Talking Forever.")
        else
            TF.focusPausedDraft()
            TF.micAction(1)
        end
    end)
    mic:SetScript("OnEnter",function(self)
        GameTooltip:SetOwner(self,"ANCHOR_LEFT")
        GameTooltip:AddLine("Talking Forever")
        if shownRoute then
            local name=TF.labels[shownRoute.kind]
            if shownRoute.target then name=name.." · "..shownRoute.target end
            GameTooltip:AddLine((shownDraft and t("Current draft: ","Bozza aperta: ") or
                t("Next draft: ","Prossima bozza: "))..name)
        elseif shownLabel then
            GameTooltip:AddLine(t("Choose a destination when chat opens.","Scegli la destinazione quando si apre la chat."))
        else
            GameTooltip:AddLine(t("No chat destination available.","Nessuna destinazione disponibile."))
        end
        if shownPaused then
            GameTooltip:AddLine(t("Left-click to return to the draft.","Clic sinistro per tornare alla bozza."))
        else
            GameTooltip:AddLine(t("Left-click to start or finish dictation.","Clic sinistro per avviare o terminare la dettatura."))
        end
        GameTooltip:AddLine(gamepadMode() and t("Choose a destination in Gamepad settings.","Scegli una destinazione nelle opzioni Gamepad.")
            or t("Right-click to change destination.","Clic destro per cambiare destinazione."))
        GameTooltip:AddLine(t("Middle-click to cancel the current phrase.","Clic centrale per annullare la frase in corso."),1,1,1,true)
        GameTooltip:Show()
    end)
    mic:SetScript("OnLeave",function() GameTooltip:Hide() end)
    updateDestination()
    label(panel,t("WoW shortcuts","Scorciatoie di WoW"),20,-374,"GameFontNormalLarge")
    local keys=label(panel,t("The optional Open chat for dictation binding opens the selected chat. You can assign it in WoW Keybindings. The floating microphone already opens chat.",
        "Il comando facoltativo «Apri la chat per dettare» apre la chat scelta. Puoi assegnarlo dai comandi di WoW. Il microfono mobile apre già la chat."),20,-403)
    keys:SetWidth(470)
    keys:SetJustifyH("LEFT")
    local result=label(panel,t("Find out what a key or mouse button does in WoW.","Scopri cosa fa in WoW un tasto o un pulsante del mouse."),20,-489)
    result:SetWidth(470)
    result:SetJustifyH("LEFT")
    local listen=CreateFrame("EditBox",nil,panel)
    listen:SetAutoFocus(false)
    listen:SetSize(1,1)
    listen:SetPoint("TOPLEFT",20,-482)
    listen:SetMaxLetters(1)
    listen:Hide()
    local probe
    local function finish(key)
        listen:ClearFocus()
        listen:Hide()
        probe:SetText(t("Test a shortcut","Prova una scorciatoia"))
        if not key then result:SetText(""); return end
        if IsShiftKeyDown() then key="SHIFT-"..key end
        if IsControlKeyDown() then key="CTRL-"..key end
        if IsAltKeyDown() then key="ALT-"..key end
        local action=GetBindingAction(key,true)
        local formatted=GetBindingText(key)
        result:SetText((formatted or key).."  —  "..(action and action~="" and
            (_G["BINDING_NAME_"..action] or action) or t("Available in WoW","Libero in WoW")))
    end
    probe=button(panel,t("Test a shortcut","Prova una scorciatoia"),20,-451,230,function()
        if InCombatLockdown() then return end
        if listen:IsShown() then finish(); return end
        listen:Show()
        listen:SetFocus()
        probe:SetText(t("Press a key…","Premi un tasto…"))
        result:SetText(t("Try a key combination or a side mouse button here. Esc cancels.",
            "Premi una combinazione o un pulsante laterale sopra questo pulsante. Esc annulla."))
    end)
    listen:SetScript("OnKeyDown",function(_,key)
        if key=="ESCAPE" then finish()
        elseif not key:match("SHIFT$") and not key:match("CTRL$") and not key:match("ALT$") then finish(key) end
    end)
    probe:HookScript("OnMouseDown",function(_,key)
        if listen:IsShown() and (key=="Button4" or key=="Button5" or key=="MiddleButton" or key=="RightButton") then
            finish(({MiddleButton="BUTTON3",RightButton="BUTTON2"})[key] or key:upper())
        end
    end)
    if listen.EnableGamePadButton then
        listen:EnableGamePadButton(true)
        listen:SetScript("OnGamePadButtonDown",function(_,key) finish(key) end)
    end
    listen:SetScript("OnEditFocusLost",function(self)
        if self:IsShown() then self:Hide(); probe:SetText(t("Test a shortcut","Prova una scorciatoia")) end
    end)
    panel:HookScript("OnHide",function() if listen:IsShown() then finish() end end)
    category=Settings.RegisterCanvasLayoutCategory(panel,panel.name)
    local gamepadPanel=CreateFrame("Frame")
    label(gamepadPanel,t("Gamepad action bar","Barra Gamepad"),20,-20,"GameFontNormalLarge")
    local gamepadResult=label(gamepadPanel,"",20,-126)
    gamepadResult:SetWidth(470)
    gamepadResult:SetJustifyH("LEFT")
    local function gamepadSetting(action,en,it,y)
        label(gamepadPanel,t(en,it),20,y-6)
        button(gamepadPanel,t("Prepare action","Prepara azione"),244,y,225,function()
            gamepadResult:SetText(prepareGamepadAction(action))
        end)
    end
    gamepadSetting("ptt","Hold to talk","Tieni premuto per parlare",-54)
    gamepadSetting("continuous","Continuous listening","Ascolto continuo",-90)
    local lock=button(gamepadPanel,"",20,-197,225,function(self)
        TF.db.lockMic=not TF.db.lockMic
        self:SetText(TF.db.lockMic and t("Unlock microphone","Sblocca microfono") or t("Lock microphone","Blocca microfono"))
    end)
    gamepadPanel:HookScript("OnShow",function()
        lock:SetText(TF.db.lockMic and t("Unlock microphone","Sblocca microfono") or t("Lock microphone","Blocca microfono"))
    end)
    button(gamepadPanel,t("Reset microphone","Ripristina microfono"),250,-197,219,function()
        TF.db.micX,TF.db.micY=nil,nil
        placeMic()
    end)
    Settings.RegisterCanvasLayoutSubcategory(category,gamepadPanel,"Gamepad")
    category:SetExpanded(true)
    Settings.RegisterAddOnCategory(category)
    minimap=CreateFrame("Button","TalkingForeverMapButton",Minimap)
    minimap:SetSize(31,31)
    minimap:SetFrameStrata("MEDIUM")
    minimap:SetFrameLevel(8)
    local rimSize=AddonCompartmentFrame and 50 or 53
    local back=minimap:CreateTexture(nil,"BACKGROUND")
    back:SetTexture(136467)
    back:SetSize(22,22)
    back:SetPoint("CENTER",minimap,"CENTER")
    local glyph=minimap:CreateTexture(nil,"ARTWORK")
    minimap.glyph=glyph
    glyph:SetTexture("Interface\\AddOns\\TalkingForever\\MicrophoneGlyph")
    local glyphSize=rimSize*20/64
    glyph:SetSize(glyphSize,glyphSize)
    glyph:SetPoint("CENTER",back,"CENTER")
    local rim=minimap:CreateTexture(nil,"OVERLAY")
    rim:SetTexture(136430)
    rim:SetSize(rimSize,rimSize)
    -- The opening in the 64 px tracking texture is centered at (19.3,18.4).
    rim:SetPoint("TOPLEFT",minimap,"CENTER",-rimSize*19.3/64,rimSize*18.4/64)
    minimap:SetHighlightTexture(136477)
    placeMapButton()
    Minimap:HookScript("OnSizeChanged",placeMapButton)
    minimap:RegisterForClicks("LeftButtonUp","RightButtonUp")
    minimap:RegisterForDrag("LeftButton")
    local dragged=false
    minimap:SetScript("OnMouseDown",function() dragged=false end)
    minimap:SetScript("OnDragStart",function(self)
        dragged=true
        GameTooltip:Hide()
        self:SetScript("OnUpdate",dragMapButton)
    end)
    minimap:SetScript("OnDragStop",function(self)
        dragMapButton()
        self:SetScript("OnUpdate",nil)
    end)
    minimap:SetScript("OnHide",function(self) self:SetScript("OnUpdate",nil) end)
    minimap:SetScript("OnClick",function(self,which)
        if dragged then dragged=false; return end
        if which=="RightButton" then showDestinationMenu(self)
        else TalkingForever_Settings() end
    end)
    minimap:SetScript("OnEnter",function(self)
        GameTooltip:SetOwner(self,"ANCHOR_LEFT")
        GameTooltip:AddLine("Talking Forever")
        if gamepadMode() then
            GameTooltip:AddLine(t("Choose a destination in the addon settings.","Scegli una destinazione nelle impostazioni dell’addon."))
        else
            GameTooltip:AddLine(t("Left-click to open settings.","Clic sinistro per aprire le impostazioni."))
            GameTooltip:AddLine(t("Right-click to choose the automatic chat destination.","Clic destro per scegliere la destinazione automatica."))
        end
        GameTooltip:AddLine(t("Drag around the minimap rim.","Trascina lungo il bordo della minimappa."))
        GameTooltip:Show()
    end)
    minimap:SetScript("OnLeave",function() GameTooltip:Hide() end)
    updateMicrophones()
    local stop=button(UIParent,t("Stop listening","Termina ascolto"),0,0,142,function()
        gamepadListening=nil
        TF.gamepadAction(4)
    end)
    stop:ClearAllPoints()
    stop:SetFrameStrata("DIALOG")
    stop:SetClampedToScreen(true)
    stop:Hide()
    local stopAnchor
    function TF.gamepadStatus(box,readyDraft)
        local pad=gamepadMode() and true or false
        if not pad and TF.padPicker and TF.padPicker:IsShown() then
            TF.padPicker:Hide()
            TF.micAction(2)
        end
        if panel:IsShown() and panelPad~=pad and not InCombatLockdown() then refreshPanel() end
        local active=TF.companionReady and TF.db.enabled and pad and not InCombatLockdown() and hookedBar~=nil
        if not active then
            resetGamepad()
        elseif holdDeadline and GetTime()>=holdDeadline then
            resetGamepad()
        elseif heldDevice then
            local state=C_GamePad.GetDeviceMappedState(heldDevice)
            if not state or not state.buttons or state.buttons[heldButton]~=true then
                -- A menu may take input before the bar sees the release. Discard that recording.
                resetGamepad()
            end
        end
        local show=active and gamepadListening and not TF.choosingDestination()
        local anchor=readyDraft and box or (mic:IsShown() and mic or UIParent)
        if show and anchor~=stopAnchor then
            stop:ClearAllPoints()
            if anchor==UIParent then
                stop:SetPoint("BOTTOM",UIParent,"BOTTOM",0,120)
            else
                stop:SetPoint("BOTTOMRIGHT",anchor,"TOPRIGHT",0,anchor==mic and 22 or 3)
            end
            stopAnchor=anchor
        end
        stop:SetShown(show and true or false)
        return active
    end
    TF.initVoiceDraft(mic,showMicDestination,function()
        hideSetup()
        updateMicrophones()
        local version=C_AddOns.GetAddOnMetadata(addonName,"Version")
        TF.notice("v" .. version .. t(" · Windows companion detected. Check the tray for microphone status.",
            " · Companion Windows rilevata. Controlla il microfono nell’area di notifica."))
    end,minimap)
    EventRegistry:RegisterCallback("ChatFrame.OnEditBoxPreSendText",function(_,box)
        if not TF.db.enabled or InCombatLockdown() or not box then return end
        local text=box:GetText()
        if (issecretvalue and issecretvalue(text)) or not text or not text:find("%S") or text:match("^%s*/") then return end
        TF.noteChatSend(box)
        TF.remember(box)
    end,TF)
end
local events=CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:RegisterEvent("GAME_PAD_DISCONNECTED")
events:SetScript("OnEvent",function(_,event,name)
    if event=="ADDON_LOADED" and name==addonName then setup()
    elseif event=="ADDON_LOADED" and name=="Blizzard_GamepadActionBars" then hookGamepadBar()
    elseif event=="PLAYER_LOGIN" then
        for _,spec in pairs(gamepadMacros) do migrateGamepadMacro(spec) end
        hookGamepadBar()
    elseif event=="PLAYER_ENTERING_WORLD" then
        events:UnregisterEvent("PLAYER_ENTERING_WORLD")
        local wait=gamepadMode() and 15 or 5
        C_Timer.After(wait,function() remindSetup(wait) end)
    elseif event=="PLAYER_REGEN_DISABLED" then
        if TF.padPicker then TF.padPicker:Hide() end
        if TF.cancelPadChat then TF.cancelPadChat() end
        resetGamepad()
        if popup then popup:Hide() end
        hideSetup()
    elseif event=="GAME_PAD_DISCONNECTED" then
        if TF.padPicker then TF.padPicker:Hide() end
        if TF.cancelPadChat then TF.cancelPadChat() end
        resetGamepad()
    end
end)
SLASH_TALKINGFOREVER1="/tf"
SLASH_TALKINGFOREVER2="/talkingforever"
SlashCmdList.TALKINGFOREVER=function(cmd)
    if cmd=="chat" then TalkingForever_OpenDraft()
    elseif cmd=="setup" then showSetup()
    elseif cmd==gamepadMacros.ptt.command or cmd==gamepadMacros.continuous.command then
        -- Recreate an older action from the Gamepad settings to update its macro.
        return
    else TalkingForever_Settings() end
end
